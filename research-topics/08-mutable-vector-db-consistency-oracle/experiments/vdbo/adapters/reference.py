"""Correct engine used to validate the oracle itself.

It keeps an in-memory table and an append-only log that is fsynced before every write is acknowledged, so it satisfies every contract in the semantic model including durability
under SIGKILL. Faulty variants override single methods to violate one contract each.
"""
from __future__ import annotations

import os
import pickle
from pathlib import Path
from typing import Optional

import numpy as np

from ..model import Filter, Hit, Record
from ..snapshot import distances
from .base import EngineAdapter

class ReferenceEngine(EngineAdapter):
    name = "reference"
    exact = True
    has_flush = True
    has_restart = True
    advertised = {c: "strict" for c in ("insert_visibility", "read_your_write", "version_replacement", "delete_safety", "filter_consistency", "durability", "restart_recovery")}

    def _store(self) -> Path:
        return Path(self.path) / "store.log"

    def open(self) -> None:
        self.disk: dict[int, Record] = {}
        self.pending: list[tuple[int, Optional[Record]]] = []
        sp = self._store()
        sp.parent.mkdir(parents=True, exist_ok=True)
        if sp.exists():
            good = 0
            with open(sp, "rb") as fh:
                while True:
                    try:
                        batch = pickle.load(fh)
                    except (EOFError, pickle.UnpicklingError):
                        break  # a torn last frame belongs to a write that was never acknowledged
                    good = fh.tell()
                    for rid, rec in batch:
                        if rec is None:
                            self.disk.pop(rid, None)
                        else:
                            self.disk[rid] = rec
            os.truncate(sp, good)
        self.log = open(sp, "ab")
        self.mem: dict[int, Record] = dict(self.disk)

    def close(self) -> None:
        self.log.close()

    def _persist(self, rec: Record) -> None:
        self.disk[rec.id] = rec
        self.pending.append((rec.id, rec))

    def _unpersist(self, rid: int) -> None:
        self.disk.pop(rid, None)
        self.pending.append((rid, None))

    def _commit(self) -> None:
        """Make everything pending durable. Called before a write is acknowledged."""
        if self.pending:
            pickle.dump(self.pending, self.log)
            self.log.flush()
            os.fsync(self.log.fileno())
            self.pending = []

    def upsert(self, records: list[Record]) -> None:
        for r in records:
            self.mem[r.id] = r
            self._persist(r)
        self._commit()

    def delete(self, ids: list[int]) -> None:
        for i in ids:
            self.mem.pop(i, None)
            self._unpersist(i)
        self._commit()

    def _visible(self) -> dict[int, Record]:
        return self.mem

    def query(self, vector: np.ndarray, k: int, filt: Filter) -> list[Hit]:
        vis = [r for r in self._visible().values() if self._filter_ok(r, filt)]
        if not vis:
            return []
        mat = np.stack([r.vector for r in vis])
        d = distances(vector, mat, self.metric)
        ids = np.array([r.id for r in vis])
        order = np.lexsort((ids, d))[:k]
        return [Hit(id=int(ids[i]), version=vis[i].version, distance=float(d[i]), metadata=dict(vis[i].metadata)) for i in order]

    def _filter_ok(self, rec: Record, filt: Filter) -> bool:
        return filt.matches(rec.metadata)

    def get(self, record_id: int) -> Optional[Hit]:
        r = self._visible().get(record_id)
        return None if r is None else Hit(id=r.id, version=r.version, distance=None, metadata=dict(r.metadata))

    def count(self) -> Optional[int]:
        return len(self._visible())
