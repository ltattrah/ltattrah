"""Controls for the concurrent checker. ``LockedEngine`` makes a sequential engine linearizable; the
others each break one property that only shows when operations overlap."""
from __future__ import annotations

import random
import threading
import time
from collections import deque
from typing import Optional

import numpy as np

from ..model import Filter, Hit, Record
from . import faulty
from .base import EngineAdapter
from .reference import ReferenceEngine


def _pause(ms: float) -> None:
    time.sleep(random.random() * ms / 1000)


class LockedEngine(EngineAdapter):
    """One global lock around every call, plus random delays inside the call but outside the lock. The
    delays stretch the overlap windows, so a checker that is too strict raises false alarms here."""

    has_restart = True

    def __init__(self, inner_cls: type = ReferenceEngine, delay_ms: float = 1.0, **kw) -> None:
        super().__init__(**kw)
        self.inner = inner_cls(**kw)
        self.name, self.exact, self.has_flush = self.inner.name, self.inner.exact, self.inner.has_flush
        self.delay_ms = delay_ms
        self.lock = threading.RLock()

    def _call(self, fn, *a):
        _pause(self.delay_ms)
        with self.lock:
            out = fn(*a)
        _pause(self.delay_ms)
        return out

    def open(self): self.inner.open()
    def close(self): self.inner.close()
    def upsert(self, records): return self._call(self.inner.upsert, records)
    def delete(self, ids): return self._call(self.inner.delete, ids)
    def query(self, vector, k, filt): return self._call(self.inner.query, vector, k, filt)
    def rebuild(self): return self._call(self.inner.rebuild)
    def flush(self): return self._call(self.inner.flush)
    def get(self, record_id): return self.inner.get(record_id)
    def count(self): return self.inner.count()


def _rank(vis: list[Record], vector: np.ndarray, k: int, filt: Filter) -> list[Hit]:
    vis = [r for r in vis if filt.matches(r.metadata)]
    if not vis:
        return []
    d = np.sqrt(np.sum((np.stack([r.vector for r in vis]) - vector) ** 2, axis=1))
    order = np.lexsort((np.array([r.id for r in vis]), d))[:k]
    return [Hit(vis[i].id, vis[i].version, float(d[i]), dict(vis[i].metadata)) for i in order]


class _Mem(EngineAdapter):
    exact = True
    has_restart = False

    def open(self) -> None:
        self.mem: dict[int, Record] = {}
        self.lock = threading.RLock()

    def close(self) -> None: ...

    def upsert(self, records: list[Record]) -> None:
        with self.lock:
            self.mem = {**self.mem, **{r.id: r for r in records}}

    def delete(self, ids: list[int]) -> None:
        with self.lock:
            self.mem = {i: r for i, r in self.mem.items() if i not in ids}

    def query(self, vector, k, filt):
        return _rank(list(self.mem.values()), vector, k, filt)

    def get(self, record_id: int) -> Optional[Hit]:
        r = self.mem.get(record_id)
        return None if r is None else Hit(r.id, r.version, None, dict(r.metadata))

    def count(self) -> Optional[int]:
        return len(self.mem)


class AsyncVisibleEngine(_Mem):
    """Acknowledges at once; searches see the write 20 ms later."""

    name = "faulty-async"

    def open(self) -> None:
        super().open()
        self.queue: deque = deque()

    def _apply(self, everything: bool = False) -> None:
        with self.lock:
            while self.queue and (everything or self.queue[0][0] <= time.perf_counter()):
                _, fn, arg = self.queue.popleft()
                fn(arg)

    def upsert(self, records):
        with self.lock:
            self.queue.append((time.perf_counter() + 0.02, super().upsert, records))

    def delete(self, ids):
        with self.lock:
            self.queue.append((time.perf_counter() + 0.02, super().delete, ids))

    def query(self, vector, k, filt):
        self._apply()
        return super().query(vector, k, filt)

    def flush(self) -> None:
        self._apply(everything=True)


class TornRecordEngine(_Mem):
    """An upsert replaces the vector first and the payload a moment later."""

    name = "faulty-torn-record"

    def upsert(self, records):
        if len(records) == 1 and (old := self.mem.get(records[0].id)) is not None:
            super().upsert([Record(old.id, old.version, records[0].vector, old.metadata)])
            _pause(4)
        super().upsert(records)


class TornSnapshotEngine(_Mem):
    """A query scans even ids, then odd ids, without holding a snapshot."""

    name = "faulty-torn-snapshot"

    def query(self, vector, k, filt):
        part = [r for i, r in self.mem.items() if i % 2 == 0]
        time.sleep(0.025)  # long enough for two writes in a row; caught on every seed tried
        return _rank(part + [r for i, r in self.mem.items() if i % 2], vector, k, filt)


class DuplicateEngine(_Mem):
    """An upsert inserts the new row first and removes the old one a moment later."""

    name = "faulty-duplicate"

    def open(self) -> None:
        super().open()
        self.extra: list[Record] = []

    def upsert(self, records):
        if len(records) > 1:
            return super().upsert(records)
        with self.lock:
            old = self.mem.get(records[0].id)
            if old is not None:
                self.extra = [*self.extra, old]
            super().upsert(records)
        _pause(4)
        with self.lock:
            self.extra = [r for r in self.extra if r is not old]

    def query(self, vector, k, filt):
        with self.lock:
            vis = [*self.mem.values(), *self.extra]
        return _rank(vis, vector, k, filt)


class LostUpdateEngine(_Mem):
    """Read-modify-write of the whole table without a lock: concurrent writers undo each other."""

    name = "faulty-lost-update"

    def upsert(self, records):
        new = {**self.mem, **{r.id: r for r in records}}
        if len(records) == 1:
            _pause(1)
        self.mem = new

    def delete(self, ids):
        new = {i: r for i, r in self.mem.items() if i not in ids}
        _pause(1)
        self.mem = new


class TwoReplicaEngine(_Mem):
    """A write reaches replica A, then replica B, then is acknowledged. Queries pick a replica at random,
    so a client can see a write and then not see it."""

    name = "faulty-nonmonotonic"

    def open(self) -> None:
        super().open()
        self.other: dict[int, Record] = {}
        self.wlock = threading.Lock()

    def _write(self, fn, arg):
        with self.wlock:  # one write at a time, so the replicas never diverge
            fn(arg)
            time.sleep(0.010)  # long enough for one query to end and another to begin
            self.other = self.mem

    def upsert(self, records): self._write(super().upsert, records)
    def delete(self, ids): self._write(super().delete, ids)

    def query(self, vector, k, filt):
        return _rank(list(random.choice((self.mem, self.other)).values()), vector, k, filt)


def _locked(cls):
    return lambda **kw: LockedEngine(inner_cls=cls, **kw)


CONCURRENT_CONTROLS = {
    "reference": _locked(ReferenceEngine),
    "faulty-approx": _locked(faulty.ApproximateEngine),
    "faulty-ghost": _locked(faulty.GhostDeleteEngine),
    "faulty-stale": _locked(faulty.StaleVersionEngine),
    "faulty-filter": _locked(faulty.FilterInconsistentEngine),
    "faulty-async": AsyncVisibleEngine,
    "faulty-torn-record": TornRecordEngine,
    "faulty-torn-snapshot": TornSnapshotEngine,
    "faulty-duplicate": DuplicateEngine,
    "faulty-lost-update": LostUpdateEngine,
    "faulty-nonmonotonic": TwoReplicaEngine,
}
# class that must be reported; the first two engines must be reported clean
CONCURRENT_EXPECTED = {
    "reference": None,
    "faulty-approx": None,
    "faulty-ghost": "ghost_result",
    "faulty-stale": "stale_version",
    "faulty-filter": "filter_inconsistency",
    "faulty-async": "stale_version",
    "faulty-torn-record": "torn_record",
    "faulty-torn-snapshot": "torn_snapshot",
    "faulty-duplicate": "duplicate_id",
    "faulty-lost-update": "lost_update",
    "faulty-nonmonotonic": "non_monotonic_read",
}
