"""Tests of the concurrent checker. The rule under test: flag only what no ordering can explain."""
from __future__ import annotations

import sys

import numpy as np
import pytest

from vdbo.adapters.faulty_concurrent import CONCURRENT_CONTROLS, CONCURRENT_EXPECTED
from vdbo.concurrent import INF, ConcParams, Read, Trace, Write, check, run_concurrent
from vdbo.model import Filter, Hit, Record

SMALL = ConcParams(n_initial=600, writes_per_writer=120, quiet_reads=40)


@pytest.fixture(autouse=True)
def fast_thread_switching():
    old = sys.getswitchinterval()
    sys.setswitchinterval(5e-4)
    yield
    sys.setswitchinterval(old)


def rec(i: int, v: int, x: float = 0.0) -> Record:
    return Record(i, v, np.array([x, 0.0], dtype=np.float32), {"cat": "a", "num": v})


def hit(r: Record) -> Hit:
    return Hit(r.id, r.version, None, dict(r.metadata))


def read(hits, inv, resp, k=10) -> Read:
    return Read(np.zeros(2), k, Filter(), [hit(r) for r in hits], inv, resp)


def classes(writes, reads, exact=False) -> list[str]:
    return sorted({v.cls for v in check(Trace("t", exact, writes, reads)).violations})


A1, A2, B1, B2 = rec(1, 1, 1.0), rec(1, 2, 1.0), rec(2, 1, 2.0), rec(2, 2, 2.0)
LOAD = [Write(1, A1, -1, 0), Write(2, B1, -1, 0)]


def test_overlapping_write_may_or_may_not_be_visible():
    w = [*LOAD, Write(1, A2, 10, 20)]
    assert classes(w, [read([A1, B1], 12, 15), read([A2, B1], 16, 18)], exact=True) == []


def test_old_version_after_acknowledgement_is_stale():
    assert classes([*LOAD, Write(1, A2, 10, 20)], [read([A1, B1], 21, 22)]) == ["stale_version"]


def test_deleted_id_after_acknowledgement_is_ghost_but_overlap_is_not():
    w = [*LOAD, Write(1, None, 10, 20)]
    assert classes(w, [read([A1, B1], 21, 22)]) == ["ghost_result"]
    assert classes(w, [read([A1, B1], 19, 22)], exact=True) == []


def test_result_from_the_future_is_ghost():
    assert classes([*LOAD, Write(1, A2, 10, 20)], [read([A2, B1], 5, 6)]) == ["ghost_result"]


def test_hit_without_metadata_is_torn():
    r = Read(np.zeros(2), 10, Filter(), [Hit(1, None, None, {}), hit(B1)], 12, 15)
    assert classes([*LOAD, Write(1, None, 10, 20)], [r]) == ["torn_record"]


def test_failed_write_may_take_effect_later_or_never():
    w = [*LOAD, Write(1, A2, 10, INF)]
    assert classes(w, [read([A1, B1], 30, 31), read([A2, B1], 40, 41)], exact=True) == []


def test_going_back_in_time_between_queries():
    w = [*LOAD, Write(1, A2, 10, 50)]
    assert classes(w, [read([A2, B1], 12, 15), read([A1, B1], 20, 25)]) == ["non_monotonic_read"]
    assert classes(w, [read([A2, B1], 12, 22), read([A1, B1], 20, 25)]) == []  # the queries overlap


def test_torn_snapshot_needs_ordered_writes():
    w = [*LOAD, Write(1, A2, 10, 20), Write(2, B2, 30, 40)]
    assert classes(w, [read([A1, B2], 5, 45)]) == ["torn_snapshot"]  # sees the later write, not the earlier one
    assert classes(w, [read([A2, B1], 5, 45)]) == []
    w = [*LOAD, Write(1, A2, 10, 35), Write(2, B2, 30, 40)]  # the writes overlap, so either order is valid
    assert classes(w, [read([A1, B2], 5, 45)]) == []


def test_missing_item_only_for_exact_engines():
    w, r = [*LOAD, Write(1, A2, 10, 20)], [read([B1], 21, 22)]
    assert classes(w, r, exact=True) == ["missing_item"]
    assert classes(w, r, exact=False) == []


def test_short_result_is_one_finding():
    many = [Write(i, rec(i, 1, float(i)), -1, 0) for i in range(1, 30)]
    r = read([w.record for w in many[:9]], 5, 6)
    v = check(Trace("t", True, many, [r])).violations
    assert [x.cls for x in v] == ["missing_item"]
    assert classes(many, [read([w.record for w in many[:10]], 5, 6)], exact=True) == []


# ---- comparison with exhaustive search


def explainable(tr: Trace) -> bool:
    """Is there an order of all operations, consistent with real time, that yields every result?"""
    ops = [(w.inv, w.resp, w) for w in tr.writes] + [(r.inv, r.resp, r) for r in tr.reads]
    if tr.audit:
        ops.append((tr.audit_at, tr.audit_at + 1, None))
    seen = set()

    def go(left: frozenset, state: tuple) -> bool:
        if not left:
            return True
        if (left, state) in seen:
            return False
        seen.add((left, state))
        first_resp = min(ops[i][1] for i in left)
        for i in left:
            if ops[i][0] > first_resp:
                continue
            op, cur = ops[i][2], dict(state)
            if isinstance(op, Write):
                if op.record is None:
                    cur.pop(op.id, None)
                else:
                    cur[op.id] = op.version
                if go(left - {i}, tuple(sorted(cur.items()))):
                    return True
            else:
                got = {k: h.version for k, h in tr.audit.items() if h} if op is None else {h.id: h.version for h in op.hits}
                ok = got == cur if (op is None or tr.exact) else got.items() <= cur.items()
                if ok and go(left - {i}, state):
                    return True
        return False

    return go(frozenset(range(len(ops))), ())


def random_trace(g: np.random.Generator) -> Trace:
    """Two ids, three to four writes, two to three queries, at random overlapping times. Results are
    picked at random from what was ever written, so that many traces are impossible and many are not."""
    n_ids, v = 2, 2
    writes = [Write(i, rec(i, 1, float(i + 1)), -1, 0) for i in range(n_ids)]
    for _ in range(int(g.integers(2, 5))):
        i, a = int(g.integers(n_ids)), float(g.uniform(1, 60))
        r = None if g.random() < 0.3 else rec(i, v, float(i + 1))
        v += 1
        writes.append(Write(i, r, a, a + float(g.uniform(1, 30))))

    def pick() -> list[Record]:
        out = []
        for i in range(n_ids):
            opts = [w.record for w in writes if w.id == i]
            if (r := opts[int(g.integers(len(opts)))]) is not None and g.random() < 0.9:
                out.append(r)
        return out

    reads = []
    for _ in range(int(g.integers(1, 4))):
        a = float(g.uniform(1, 80))
        reads.append(read(pick(), a, a + float(g.uniform(1, 25))))
    tr = Trace("t", bool(g.random() < 0.5), writes, reads)
    if g.random() < 0.5:
        final = {r.id: hit(r) for r in pick()}
        tr.audit_at, tr.audit = 120.0, {i: final.get(i) for i in range(n_ids)}
    return tr


def test_checker_never_flags_an_explainable_history():
    g = np.random.default_rng(0)
    impossible = caught = 0
    for n in range(6000):
        tr = random_trace(g)
        flagged = [v for v in check(tr).violations]
        ok = explainable(tr)
        assert not (ok and flagged), (n, flagged, tr)
        impossible += not ok
        caught += (not ok) and bool(flagged)
    assert 1000 < impossible < 5500  # both kinds occur often enough for the comparison to mean something
    assert caught / impossible > 0.9, f"caught {caught} of {impossible}"


# ---- controls


@pytest.mark.parametrize("engine", sorted(CONCURRENT_CONTROLS))
def test_concurrent_controls(engine):
    """Rare interleavings can miss a planted fault on one seed, so up to five seeds may be tried. A class
    that must not appear is checked on every run."""
    want = CONCURRENT_EXPECTED[engine]
    for seed in range(1, 6):
        tr = run_concurrent(lambda path: CONCURRENT_CONTROLS[engine](path=path, dim=SMALL.dim), seed, SMALL)
        rep = check(tr)
        got = {k for k, n in rep.counts().items() if n}
        assert not tr.errors
        assert rep.exposure["reads_with_contested_hit"] >= 10
        if want is None:
            assert not got, rep.violations[:3]
            if seed == 2:
                return
        elif want in got:
            return
    pytest.fail(f"{want} not detected on any of five seeds")
