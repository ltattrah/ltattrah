"""Standalone reproduction against a Qdrant server with default settings (needs qdrant-client).

One writer moves point 1 between two complete states with single upserts, wait=true:

    A: vector (0, 0), payload {"state": "a"}
    B: vector (9, 9), payload {"state": "b"}

The reader asks for the nearest points to (0, 0) with the filter state = "a". Point 1 may come back in
state A or not at all.

    python qdrant_server_torn_result.py URL [seconds] [serial | delete]

serial: the same calls one after another (control). delete: the writer deletes point 1 instead of moving it;
500 other points always match, so the reader must always get the 3 results it asks for.
"""
import sys
import threading
import time

from qdrant_client import QdrantClient
from qdrant_client import models as m

url, seconds, mode = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 12, (sys.argv[3:] or ["move"])[0]
c, w = QdrantClient(url=url), QdrantClient(url=url)
if c.collection_exists("repro"):
    c.delete_collection("repro")
c.create_collection("repro", vectors_config=m.VectorParams(size=2, distance=m.Distance.EUCLID))
c.upsert("repro", [m.PointStruct(id=i, vector=[3 + i / 500, 0.0], payload={"state": "a"}) for i in range(100, 600)], wait=True)
A = m.PointStruct(id=1, vector=[0.0, 0.0], payload={"state": "a"})
B = m.PointStruct(id=1, vector=[9.0, 9.0], payload={"state": "b"})


def step(n):
    if n % 2 == 0:
        w.upsert("repro", [A], wait=True)
    elif mode == "delete":
        w.delete("repro", m.PointIdsList(points=[1]), wait=True)
    else:
        w.upsert("repro", [B], wait=True)


stop = threading.Event()


def writer():
    n = 0
    while not stop.is_set():
        step(n)
        n += 1


t = threading.Thread(target=writer)
if mode != "serial":
    t.start()
queries = wrong = short = 0
example = None
end = time.time() + seconds
while time.time() < end:
    if mode == "serial":
        step(queries)
    r = c.query_points("repro", query=[0.0, 0.0], limit=3, with_payload=True,
                       query_filter=m.Filter(must=[m.FieldCondition(key="state", match=m.MatchValue(value="a"))])).points
    queries += 1
    short += len(r) < 3
    for p in r:
        if (p.payload or {}).get("state") != "a":
            wrong += 1
            example = example or (p.id, p.score, p.payload)
stop.set()
if mode != "serial":
    t.join()
print(f"qdrant {c.info().version} {mode}: {queries} queries, {wrong} returned a point that contradicts the filter, {short} returned fewer than 3 points; e.g. {example}")
