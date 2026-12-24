"""Concurrent histories: several client threads write and read, and the checker flags a result only if
**no valid ordering of the overlapping operations could explain it**.

Every operation is logged with an invocation and a response time from one monotonic clock. An operation
takes effect at some unknown instant between the two, so writes that overlap a query may or may not be
visible to it, and both outcomes are accepted. This is linearizability checked with necessary conditions
only: whatever is flagged is impossible under every order, but some impossible histories go unflagged.

Findings, from weakest to strongest assumption about what the engine promises:

* ``ghost_result``, ``stale_version``, ``filter_inconsistency``, ``torn_record``, ``duplicate_id``: one
  returned item is impossible on its own.
* ``missing_item`` (exact engines only): a record untouched during the query should have been returned.
* ``lost_update``: after all clients stopped, a record is in a state no order allows.
* ``durability_loss``: that final state changes when the engine is closed and reopened.
* ``non_monotonic_read``: impossible only because an earlier query had already seen the newer version.
* ``torn_snapshot``: each item is possible, but no single instant explains all items of the result.

The last two are promises that engines often do not make for searches. Report them, but call them
violations only where the engine documents the guarantee.
"""
from __future__ import annotations

import contextlib
import itertools
import math
import shutil
import tempfile
import threading
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from .adapters.base import EngineAdapter
from .model import CATEGORIES, Filter, Hit, Record

INF = math.inf
CLASSES = ("ghost_result", "stale_version", "filter_inconsistency", "torn_record", "duplicate_id", "missing_item",
           "lost_update", "durability_loss", "non_monotonic_read", "torn_snapshot")
DIST_TOL = 1e-3


@dataclass
class Write:
    id: int
    record: Optional[Record]  # None for a delete
    inv: float
    resp: float  # INF if the call raised: it may take effect at any later time, or never
    thread: int = -1

    @property
    def version(self) -> Optional[int]:
        return None if self.record is None else self.record.version


@dataclass
class Read:
    query: np.ndarray
    k: int
    filter: Filter
    hits: list[Hit]
    inv: float
    resp: float
    thread: int = -1


@dataclass
class Trace:
    engine: str
    exact: bool
    writes: list[Write]  # the initial load is included with inv = -1, resp = 0
    reads: list[Read]
    audit_at: float = INF
    audit: dict[int, Optional[Hit]] = field(default_factory=dict)
    count: Optional[int] = None
    reopened: dict[int, Optional[Hit]] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    engine_version: str = ""


@dataclass
class Violation:
    cls: str
    read: Optional[int]
    id: Optional[int]
    detail: str


@dataclass
class Report:
    violations: list[Violation]
    exposure: dict[str, int]

    def counts(self) -> dict[str, int]:
        c = Counter(v.cls for v in self.violations)
        return {k: c.get(k, 0) for k in CLASSES}


# ---------------------------------------------------------------- checker


def check(trace: Trace) -> Report:
    by_id: dict[int, list[Write]] = defaultdict(list)
    by_version: dict[tuple[int, int], Write] = {}
    for w in trace.writes:
        by_id[w.id].append(w)
        if w.record is not None:
            by_version[(w.id, w.version)] = w

    # A write has certainly taken effect once it was acknowledged, or once some query returned it.
    seen_by: dict[int, float] = {}
    for r in trace.reads:
        for h in r.hits:
            w = by_version.get((h.id, h.version))
            if w is not None:
                seen_by[id(w)] = min(seen_by.get(id(w), INF), r.resp)

    def acked(w: Write) -> float:
        return w.resp

    def effective(w: Write) -> float:
        return min(w.resp, seen_by.get(id(w), INF))

    def superseded_by(w: Write, before: float, eff: Callable[[Write], float]) -> list[Write]:
        """Writes to the same id that certainly follow ``w`` and certainly precede ``before``."""
        return [x for x in by_id[w.id] if x is not w and x.inv > eff(w) and eff(x) < before]

    # arrays for the missing-item rule
    recs = [w for w in trace.writes if w.record is not None]
    mat = np.stack([w.record.vector for w in recs]).astype(np.float64)
    inv, resp = np.array([w.inv for w in recs]), np.array([w.resp for w in recs])
    rival = np.array([min((x.inv for x in by_id[w.id] if x is not w and not x.resp < w.inv), default=INF) for w in recs])
    cats = np.array([w.record.metadata["cat"] for w in recs])
    nums = np.array([w.record.metadata["num"] for w in recs])
    ids = np.array([w.id for w in recs])
    squared = _reports_squared(trace, by_version)

    out: list[Violation] = []
    exp = Counter(reads=len(trace.reads), writes=sum(w.inv >= 0 for w in trace.writes))
    live_writes = sorted((w.inv, w.resp) for w in trace.writes if w.inv >= 0)
    w_inv = np.array([a for a, _ in live_writes]) if live_writes else np.zeros(0)
    w_resp = np.array([b for _, b in live_writes]) if live_writes else np.zeros(0)

    for ri, r in enumerate(trace.reads):
        exp["reads_overlapping_a_write"] += bool(np.any((w_inv < r.resp) & (w_resp > r.inv)))
        contested = 0
        valid: list[tuple[Write, float]] = []
        for hid, n in Counter(h.id for h in r.hits).items():
            if n > 1:
                out.append(Violation("duplicate_id", ri, hid, f"returned {n} times: versions {[h.version for h in r.hits if h.id == hid]}"))
        for h in r.hits:
            w = by_version.get((h.id, h.version))
            if h.version is None:
                out.append(Violation("torn_record", ri, h.id, "returned without its metadata"))
                continue
            if w is None or w.inv >= r.resp:
                out.append(Violation("ghost_result", ri, h.id, f"v{h.version} was not written before the query ended"))
                continue
            contested += any(x.inv < r.resp and x.resp > r.inv for x in by_id[h.id])
            late = superseded_by(w, r.inv, acked)
            if late:
                last = max(late, key=lambda x: x.inv)
                cls = "ghost_result" if last.record is None else "stale_version"
                out.append(Violation(cls, ri, h.id, f"returned v{h.version}; {'delete' if last.record is None else f'v{last.version}'} acknowledged {(r.inv - last.resp) * 1e3:.2f} ms before the query"))
                continue
            late = superseded_by(w, r.inv, effective)
            if late:
                last = max(late, key=lambda x: x.inv)
                out.append(Violation("non_monotonic_read", ri, h.id, f"returned v{h.version} after an earlier query had returned v{last.version}"))
                continue
            if not r.filter.matches(w.record.metadata):
                out.append(Violation("filter_inconsistency", ri, h.id, f"v{h.version} {w.record.metadata} violates {r.filter.describe()}"))
                continue
            d2 = float(np.sum((w.record.vector.astype(np.float64) - r.query) ** 2))
            true = d2 if squared else math.sqrt(d2)
            if h.metadata != w.record.metadata:
                out.append(Violation("torn_record", ri, h.id, f"v{h.version} has metadata {w.record.metadata}, returned {h.metadata}"))
                continue
            if h.distance is not None and abs(h.distance - true) > DIST_TOL * max(1.0, true):
                out.append(Violation("torn_record", ri, h.id, f"v{h.version} is at distance {true:.4f}, engine reported {h.distance:.4f}"))
                continue
            valid.append((w, d2))
        exp["contested_hits"] += contested
        exp["reads_with_contested_hit"] += contested > 0

        # One instant for the whole result: it must follow every write it shows and precede every write
        # that certainly replaced one of them.
        if len({w.id for w, _ in valid}) == len(valid) and valid:
            newest = max((w for w, _ in valid), key=lambda w: w.inv)
            hidden = [x for w, _ in valid for x in by_id[w.id] if x is not w and x.inv > effective(w)]
            exp["reads_with_order_constraint"] += bool(hidden)
            first = min(hidden, key=effective, default=None)
            if first is not None and effective(first) < newest.inv:
                out.append(Violation("torn_snapshot", ri, first.id, f"shows id {newest.id} v{newest.version} but not the earlier {'delete' if first.record is None else f'v{first.version}'} of id {first.id}"))

        if trace.exact:
            d2 = np.sum((mat - r.query) ** 2, axis=1)
            due = (resp < r.inv) & (rival > r.resp) & ~np.isin(ids, [h.id for h in r.hits])
            f = r.filter
            if f.cat is not None:
                due &= cats == f.cat
            if f.num_min is not None:
                due &= nums >= f.num_min
            if f.num_max is not None:
                due &= nums <= f.num_max
            full = len(r.hits) >= r.k
            if full:
                worst = max((d for _, d in valid), default=-INF)
                due &= d2 < worst * (1 - DIST_TOL) - 1e-6
            missing = np.flatnonzero(due)
            if len(missing) and not full:  # one finding per query: which of the candidates was dropped is unknown
                out.append(Violation("missing_item", ri, None, f"returned {len(r.hits)} of {r.k} although {len(r.hits) + len(missing)} or more items match"))
                missing = ()
            for j in missing:
                out.append(Violation("missing_item", ri, int(ids[j]), f"v{recs[j].version} was acknowledged {(r.inv - max(resp[j], 0)) * 1e3:.2f} ms before the query and is closer than a returned item"))

    # quiescent state
    lo = hi = 0
    for rid, ws in by_id.items():
        possible = [w for w in ws if not superseded_by(w, trace.audit_at, effective)]
        can_be_absent = any(w.record is None for w in possible) or all(w.resp == INF and id(w) not in seen_by for w in ws)
        versions = {w.version for w in possible if w.record is not None}
        lo += not can_be_absent
        hi += bool(versions)
        if rid not in trace.audit:
            continue
        exp["audited_ids"] += 1
        got = trace.audit[rid]
        if (got is None and not can_be_absent) or (got is not None and got.version not in versions):
            out.append(Violation("lost_update", None, rid, f"final state {'absent' if got is None else f'v{got.version}'}; possible {sorted(versions)}{' or absent' if can_be_absent else ''}"))
        if rid in trace.reopened:
            again = trace.reopened[rid]
            if (got and got.version) != (again and again.version):
                out.append(Violation("durability_loss", None, rid, f"v{got.version if got else None} before reopening, v{again.version if again else None} after"))
    if trace.count is not None and not lo <= trace.count <= hi:
        out.append(Violation("lost_update", None, None, f"final count {trace.count}, possible {lo} to {hi}"))
    return Report(out, dict(exp))


def _reports_squared(trace: Trace, by_version: dict) -> bool:
    """Engines report either the L2 distance or its square. Pick whichever fits most returned items."""
    e_sq, e_root = [], []
    for r in trace.reads[:200]:
        for h in r.hits:
            w = by_version.get((h.id, h.version))
            if w is not None and h.distance is not None:
                d2 = float(np.sum((w.record.vector.astype(np.float64) - r.query) ** 2))
                e_sq.append(abs(h.distance - d2))
                e_root.append(abs(h.distance - math.sqrt(d2)))
    return not e_sq or float(np.median(e_sq)) <= float(np.median(e_root))


# ---------------------------------------------------------------- workload


@dataclass
class ConcParams:
    n_initial: int = 2000
    dim: int = 16
    k: int = 10
    writers: int = 3
    readers: int = 3
    writes_per_writer: int = 300
    hot_ids: int = 40  # ids that every writer updates, placed close together so that results contain several
    hot_share: float = 0.6  # of writes
    delete_share: float = 0.25
    filter_share: float = 0.4
    maintenance_every: float = 0.25  # seconds between rebuild + flush calls (0 disables)
    quiet_reads: int = 100  # queries after all clients have stopped
    settle: float = 0.2
    think_ms: float = 4.0  # mean pause of a writer between calls, so that queries land around every write
    max_seconds: float = 20.0
    serial_writes: int = 0  # 1: one write, flush or rebuild at a time, for engines that ask callers to serialize writes


def run_concurrent(factory: Callable[[str], EngineAdapter], seed: int, p: ConcParams) -> Trace:
    """Scripts are deterministic per thread; the interleaving is not, which is why it is logged."""
    tmp = tempfile.mkdtemp(prefix="vdbo-conc-")
    eng = factory(tmp)
    try:
        return _run(eng, seed, p)
    finally:
        try:
            eng.close()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(tmp, ignore_errors=True)


def _run(eng: EngineAdapter, seed: int, p: ConcParams) -> Trace:
    root = np.random.SeedSequence(seed)
    seeds = root.spawn(p.writers + p.readers + 2)
    rng = np.random.default_rng(seeds[-1])
    centers = rng.normal(0, 1, size=(8, p.dim))
    hot = list(range(p.hot_ids))

    def vec(g: np.random.Generator, rid: int) -> np.ndarray:
        c, s = (centers[0], 0.15) if rid < p.hot_ids else (centers[1 + g.integers(7)], 0.35)
        return (c + g.normal(0, s, p.dim)).astype(np.float32)

    def meta(g: np.random.Generator) -> dict:
        return {"cat": str(CATEGORIES[g.integers(len(CATEGORIES))]), "num": int(g.integers(0, 100))}

    Path(eng.path).mkdir(parents=True, exist_ok=True)
    eng.open()
    writes = [Write(i, Record(i, 1, vec(rng, i), meta(rng)), -1.0, 0.0) for i in range(p.n_initial)]
    for s in range(0, p.n_initial, 500):
        eng.upsert([w.record for w in writes[s:s + 500]])
    eng.rebuild()
    eng.flush()

    trace = Trace(eng.name, eng.exact, writes, [], engine_version=eng.version_info())
    versions = itertools.count(2)
    recent: deque[Record] = deque((writes[i].record for i in hot), maxlen=60)
    stop = threading.Event()
    start = threading.Barrier(p.writers + p.readers + 1)
    logs: list[list] = [[] for _ in range(p.writers + p.readers)]
    errors: list[str] = []
    write_gate = threading.Lock() if p.serial_writes else contextlib.nullcontext()
    t0 = time.perf_counter() - 1e-3  # keep every live timestamp strictly after the initial load

    def now() -> float:
        return time.perf_counter() - t0

    def session() -> EngineAdapter:
        return eng.session()

    def writer(t: int) -> None:
        g = np.random.default_rng(seeds[t])
        s = session()
        start.wait()
        for n in range(p.writes_per_writer):
            if now() > p.max_seconds:
                break
            u = g.random()
            if u < p.hot_share:
                rid = int(g.integers(p.hot_ids))
            elif u < p.hot_share + 0.2:  # brand-new id
                rid = p.n_initial + t * 1_000_000 + n
            else:  # id that only this writer touches
                rid = p.hot_ids + t + p.writers * int(g.integers((p.n_initial - p.hot_ids) // p.writers))
            rec = None if g.random() < p.delete_share else Record(rid, next(versions), vec(g, rid), meta(g))
            time.sleep(g.random() * 2 * p.think_ms / 1000)
            if rec is not None:
                recent.append(rec)  # announced before the call, so readers can aim at a write in flight
            with write_gate:
                a = now()
                try:
                    s.delete([rid]) if rec is None else s.upsert([rec])
                    b = now()
                except Exception as exc:  # noqa: BLE001 - outcome unknown
                    b = INF
                    errors.append(f"write: {type(exc).__name__}: {exc}"[:300])
            logs[t].append(Write(rid, rec, a, b, t))
        s.end_session(eng)

    def one_read(s: EngineAdapter, g: np.random.Generator, t: int, log: list) -> None:
        u = g.random()
        if u < 0.45:
            near = recent[-int(g.integers(1, 4))]  # probably in flight or just acknowledged
        elif u < 0.8:
            near = recent[int(g.integers(len(recent)))]
        else:
            near = writes[int(g.integers(p.n_initial))].record
        q = (near.vector + g.normal(0, 0.02, p.dim)).astype(np.float32)
        f = Filter(cat=near.metadata["cat"]) if g.random() < p.filter_share else Filter()
        a = now()
        try:
            hits = s.query(q, p.k, f)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"read: {type(exc).__name__}: {exc}"[:300])
            return
        log.append(Read(q.astype(np.float64), p.k, f, hits, a, now(), t))

    def reader(t: int) -> None:
        g = np.random.default_rng(seeds[t])
        s = session()
        start.wait()
        while not stop.is_set():
            one_read(s, g, t, logs[t])
        s.end_session(eng)

    def maintenance() -> None:
        s = session()
        while p.maintenance_every and not stop.wait(p.maintenance_every):
            try:
                with write_gate:
                    s.rebuild()
                    s.flush()
            except Exception as exc:  # noqa: BLE001
                errors.append(f"maintenance: {type(exc).__name__}: {exc}"[:300])
        s.end_session(eng)

    ws = [threading.Thread(target=writer, args=(t,), daemon=True) for t in range(p.writers)]
    rs = [threading.Thread(target=reader, args=(p.writers + t,), daemon=True) for t in range(p.readers)]
    mt = threading.Thread(target=maintenance, daemon=True)
    for th in (*ws, *rs, mt):
        th.start()
    start.wait()
    for th in ws:
        th.join(p.max_seconds + 60)
    stop.set()
    for th in (*rs, mt):
        th.join(60)
    hung = [th for th in (*ws, *rs, mt) if th.is_alive()]
    if hung:
        raise RuntimeError(f"{len(hung)} client threads did not finish: possible deadlock in {eng.name}")

    for t in range(p.writers):
        writes.extend(logs[t])
    for t in range(p.readers):
        trace.reads.extend(logs[p.writers + t])
    eng.flush()
    time.sleep(p.settle)
    g = np.random.default_rng(seeds[-2])
    for _ in range(p.quiet_reads):
        one_read(eng, g, -1, trace.reads)
    trace.audit_at = now()
    touched = sorted({w.id for w in writes if w.inv >= 0})
    trace.audit = {i: eng.get(i) for i in touched}
    trace.count = eng.count()
    if eng.has_restart:
        eng.restart()
        trace.reopened = {i: eng.get(i) for i in touched}
    trace.errors = errors
    return trace
