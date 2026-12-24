"""Standalone reproduction, using only pymilvus and the standard library.

One thread does all the writing: it upserts record 1 with an increasing counter, waits for the
acknowledgement, and flushes after every 20th upsert. Another thread only searches, at consistency level
Strong. This stays inside what milvus-lite's README supports: concurrent reads, serialized writes.
A search that starts after counter value c was acknowledged must return c or a later value.

    python milvus_lite_flush_visibility.py [seconds] [noflush]
"""
import sys
import tempfile
import threading
import time
from importlib.metadata import version

from pymilvus import DataType, MilvusClient

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 10
flush = "noflush" not in sys.argv
c = MilvusClient(uri=tempfile.mkdtemp(prefix="milvus-repro-") + "/m.db")
schema = c.create_schema(auto_id=False, enable_dynamic_field=False)
schema.add_field("id", DataType.INT64, is_primary=True)
schema.add_field("vector", DataType.FLOAT_VECTOR, dim=2)
schema.add_field("n", DataType.INT64)
idx = c.prepare_index_params()
idx.add_index(field_name="vector", index_type="FLAT", metric_type="L2")
c.create_collection("repro", schema=schema, index_params=idx, consistency_level="Strong")
c.insert("repro", [{"id": i, "vector": [5.0 + i / 100, 0.0], "n": 0} for i in range(100, 600)])
c.upsert("repro", [{"id": 1, "vector": [0.0, 0.0], "n": 0}])
c.flush("repro")
c.load_collection("repro")

acked = flushes = 0
stop = threading.Event()


def writer():
    global acked, flushes
    n = 0
    while not stop.is_set():
        n += 1
        c.upsert("repro", [{"id": 1, "vector": [0.0, 0.0], "n": n}])
        acked = n
        if flush and n % 20 == 0:
            c.flush("repro")
            flushes += 1


th = threading.Thread(target=writer)
th.start()
searches = old = absent = worst = 0
end = time.time() + seconds
while time.time() < end:
    floor = acked
    hits = c.search("repro", data=[[0.0, 0.0]], limit=1, output_fields=["n"], consistency_level="Strong")[0]
    got = hits[0]["entity"]["n"] if hits and hits[0]["id"] == 1 else None
    searches += 1
    absent += got is None
    if got is not None and got < floor:
        old += 1
        worst = max(worst, floor - got)
stop.set()
th.join()
print(f"milvus-lite {version('milvus-lite')}, pymilvus {version('pymilvus')}: {acked} upserts, {flushes} flushes, {searches} searches, "
      f"{old} returned an acknowledged-over value (up to {worst} updates behind), {absent} did not return the record")
