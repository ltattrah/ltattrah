"""Server-mode engines. Each adapter starts its own server process on a free port and talks to it over HTTP,
so ``close`` followed by ``open`` is a real server restart.

``chroma-server`` uses the ``chroma`` command of the installed package. ``qdrant-server`` needs a server
binary: set QDRANT_BIN to its path.
"""
from __future__ import annotations

import copy
import ctypes
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

import chromadb
import numpy as np
from qdrant_client import QdrantClient
from qdrant_client import models as qm

from ..model import Filter, Hit
from .chroma_local import COLLECTION, ChromaEngine
from .qdrant_local import QdrantLocalEngine


def qdrant_binary() -> Optional[str]:
    return os.environ.get("QDRANT_BIN") or shutil.which("qdrant")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _die_with_parent() -> None:
    """Linux: SIGKILL the server when the adapter's process dies. The crash campaign kills that process, and
    a server that outlived it would turn every crash test into no test at all."""
    ctypes.CDLL(None).prctl(1, signal.SIGKILL)  # 1 = PR_SET_PDEATHSIG


class _Server:
    """A child process that is ready once ``probe`` stops raising."""

    def __init__(self, cmd: list[str], probe, cwd: str, env: Optional[dict] = None, timeout: float = 60) -> None:
        self.log = open(Path(cwd) / "server.log", "ab")
        self.proc = subprocess.Popen(cmd, cwd=cwd, stdout=self.log, stderr=self.log, env={**os.environ, **(env or {})}, preexec_fn=_die_with_parent)
        end = time.time() + timeout
        while True:
            try:
                probe()
                return
            except Exception:  # noqa: BLE001 - not up yet
                if self.proc.poll() is not None or time.time() > end:
                    self.stop()
                    raise RuntimeError(f"server did not start: {(Path(cwd) / 'server.log').read_text()[-800:]}") from None
                time.sleep(0.1)

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.log.close()


class ChromaServerEngine(ChromaEngine):
    name = "chroma-server"

    def open(self) -> None:
        port = _free_port()
        exe = Path(sys.executable).with_name("chroma")
        self.server = _Server([str(exe), "run", "--path", str(Path(self.path) / "data"), "--port", str(port)],
                              lambda: chromadb.HttpClient(host="127.0.0.1", port=port).heartbeat(), self.path)
        self.client = chromadb.HttpClient(host="127.0.0.1", port=port)
        space = {"l2": "l2", "cosine": "cosine", "dot": "ip"}[self.metric]
        self.col = self.client.get_or_create_collection(COLLECTION, configuration={"hnsw": {"space": space}})

    def close(self) -> None:
        super().close()
        if getattr(self, "server", None):
            self.server.stop()
            self.server = None

    def version_info(self) -> str:
        return f"chromadb {chromadb.__version__} (chroma run, HTTP client, HNSW)"


class QdrantServerEngine(QdrantLocalEngine):
    """Thresholds are set to their practical minimum so that the optimizer rewrites segments during the
    run. Searches ask for exact results; the ``hnsw`` variant uses the index instead."""

    name = "qdrant-server"
    exact = True
    advertised = {**QdrantLocalEngine.advertised, "insert_visibility": "after a call with wait=true returns",
                  "durability": "write-ahead log", "restart_recovery": "WAL replay on start"}

    def open(self) -> None:
        http, grpc = _free_port(), _free_port()
        env = {"QDRANT__SERVICE__HTTP_PORT": str(http), "QDRANT__SERVICE__GRPC_PORT": str(grpc), "QDRANT__SERVICE__HOST": "127.0.0.1",
               "QDRANT__STORAGE__STORAGE_PATH": str(Path(self.path) / "storage"), "QDRANT__STORAGE__SNAPSHOTS_PATH": str(Path(self.path) / "snapshots"),
               "QDRANT__TELEMETRY_DISABLED": "true", "QDRANT__LOG_LEVEL": "WARN"}
        self.url = f"http://127.0.0.1:{http}"
        self.server = _Server([qdrant_binary()], lambda: self._connect().get_collections(), self.path, env)
        self.client = self._connect()
        self.server_version = self.client.info().version
        if not self.client.collection_exists(COLLECTION):
            dist = {"l2": qm.Distance.EUCLID, "cosine": qm.Distance.COSINE, "dot": qm.Distance.DOT}[self.metric]
            self.client.create_collection(COLLECTION, vectors_config=qm.VectorParams(size=self.dim, distance=dist),
                                          hnsw_config=qm.HnswConfigDiff(full_scan_threshold=10),
                                          optimizers_config=qm.OptimizersConfigDiff(indexing_threshold=10, default_segment_number=2, deleted_threshold=0.05, vacuum_min_vector_number=100, flush_interval_sec=1))
            for field, kind in (("cat", qm.PayloadSchemaType.KEYWORD), ("num", qm.PayloadSchemaType.INTEGER)):
                self.client.create_payload_index(COLLECTION, field, kind, wait=True)

    def _connect(self) -> QdrantClient:
        return QdrantClient(url=self.url, timeout=30)

    def session(self) -> "QdrantServerEngine":
        twin = copy.copy(self)  # own HTTP client per thread, same server
        twin.client, twin.server = self._connect(), None
        return twin

    def close(self) -> None:
        self.client.close()
        if getattr(self, "server", None):
            self.server.stop()
            self.server = None

    def query(self, vector: np.ndarray, k: int, filt: Filter) -> list[Hit]:
        res = self.client.query_points(COLLECTION, query=vector.astype(float).tolist(), limit=k, query_filter=self._filter(filt), with_payload=True,
                                       search_params=qm.SearchParams(exact=self.exact))
        return [Hit(id=int(p.id), version=(p.payload or {}).get("_v"), distance=float(p.score), metadata={k: v for k, v in (p.payload or {}).items() if k != "_v"}) for p in res.points]

    def version_info(self) -> str:
        return f"qdrant server {self.server_version} ({'exact' if self.exact else 'HNSW'} search, aggressive optimizer)"

    @classmethod
    def hnsw(cls, **kw) -> "QdrantServerEngine":
        eng = cls(**kw)
        eng.name, eng.exact = "qdrant-server-hnsw", False
        return eng
