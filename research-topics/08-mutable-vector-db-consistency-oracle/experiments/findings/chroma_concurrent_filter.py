"""Standalone reproduction, using only chromadb and the standard library.

One writer flips record "x" between two states with single upserts:

    A: embedding near (0, 0), metadata {"state": "a"}
    B: embedding near (9, 9), metadata {"state": "b"}

One reader asks for the nearest records with where={"state": "a"}. Whatever the timing, "x" may be returned
in state A or not at all. Returning it with metadata {"state": "b"} contradicts the filter of the same
query, and returning B's metadata with A's distance describes a record that never existed.

    python chroma_concurrent_filter.py [persistent|ephemeral|http] [seconds]
"""
import atexit
import os
import subprocess
import sys
import tempfile
import threading
import time

import chromadb

mode = sys.argv[1] if len(sys.argv) > 1 else "persistent"
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 10
tmp = tempfile.mkdtemp(prefix="chroma-repro-")
server = None
if mode == "http":
    exe = os.path.join(os.path.dirname(sys.executable), "chroma")
    server = subprocess.Popen([exe, "run", "--path", tmp, "--port", "8123"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    atexit.register(server.terminate)
    for _ in range(60):
        try:
            client = chromadb.HttpClient(host="127.0.0.1", port=8123)
            break
        except Exception:
            time.sleep(0.25)
else:
    client = chromadb.PersistentClient(path=tmp) if mode == "persistent" else chromadb.EphemeralClient()

col = client.create_collection("repro", configuration={"hnsw": {"space": "l2"}})
col.add(ids=[f"f{i}" for i in range(500)], embeddings=[[3.0 + i / 500, 0.0] for i in range(500)], metadatas=[{"state": "a"}] * 500)
A = dict(ids=["x"], embeddings=[[0.0, 0.0]], metadatas=[{"state": "a"}])
B = dict(ids=["x"], embeddings=[[9.0, 9.0]], metadatas=[{"state": "b"}])
col.upsert(**A)

stop = threading.Event()
stats = dict(writes=0, queries=0, x_returned=0, wrong_metadata=0, b_metadata_with_a_distance=0, a_metadata_with_b_distance=0)


def writer():
    while not stop.is_set():
        for s in (B, A):
            col.upsert(**s)
            stats["writes"] += 1


th = threading.Thread(target=writer)
if len(sys.argv) <= 3:  # any third argument: control run without a concurrent writer
    th.start()
end = time.time() + seconds
while time.time() < end:
    if not th.is_alive():  # control: the same upserts, but never during a query
        col.upsert(**(B if stats["writes"] % 2 == 0 else A))
        stats["writes"] += 1
    r = col.query(query_embeddings=[[0.0, 0.0]], n_results=3, where={"state": "a"}, include=["metadatas", "distances"])
    stats["queries"] += 1
    for i, m, d in zip(r["ids"][0], r["metadatas"][0], r["distances"][0]):
        if i == "x":
            stats["x_returned"] += 1
            stats["wrong_metadata"] += m["state"] != "a"
            stats["b_metadata_with_a_distance"] += m["state"] == "b" and d < 1
            stats["a_metadata_with_b_distance"] += m["state"] == "a" and d > 1
stop.set()
if th.is_alive():
    th.join()
print(f"chromadb {chromadb.__version__} {mode}{' (no concurrency)' if len(sys.argv) > 3 else ''}: {stats}")
