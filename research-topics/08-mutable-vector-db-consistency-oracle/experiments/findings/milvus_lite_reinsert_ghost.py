"""Standalone reproduction, using only pymilvus and the standard library. Still fails on main after PR #407.

One thread does all the writing, one at a time: upsert record 1, flush, delete it, upsert it again with a
higher counter. Another thread only searches, at level Strong, with a filter that every record satisfies.
Once the delete of counter value n is acknowledged, no later search may return n.

    python milvus_lite_reinsert_ghost.py [seconds] [nofilter]
"""
import sys
import tempfile
import threading
import time

from pymilvus import DataType, MilvusClient

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 20
expr = "" if "nofilter" in sys.argv else "n >= 0"
c = MilvusClient(uri=tempfile.mkdtemp() + "/m.db")
schema = c.create_schema(auto_id=False)
schema.add_field("id", DataType.INT64, is_primary=True)
schema.add_field("vector", DataType.FLOAT_VECTOR, dim=2)
schema.add_field("n", DataType.INT64)
idx = c.prepare_index_params()
idx.add_index(field_name="vector", index_type="FLAT", metric_type="L2")
c.create_collection("repro", schema=schema, index_params=idx, consistency_level="Strong")
c.insert("repro", [{"id": i, "vector": [5.0 + i / 1000, 0.0], "n": 0} for i in range(100, 2100)])
c.load_collection("repro")

deleted = 0  # highest counter value whose delete was acknowledged
stop = threading.Event()


def writer():
    global deleted
    n = 0
    while not stop.is_set():
        n += 1
        c.upsert("repro", [{"id": 1, "vector": [0.0, 0.0], "n": n}])
        c.flush("repro")
        c.delete("repro", ids=[1])
        deleted = n
        time.sleep(0.01)


t = threading.Thread(target=writer)
t.start()
searches = wrong = 0
end = time.time() + seconds
while time.time() < end:
    floor = deleted
    hits = c.search("repro", data=[[0.0, 0.0]], limit=1, filter=expr, output_fields=["n"], consistency_level="Strong")[0]
    searches += 1
    wrong += bool(hits) and hits[0]["id"] == 1 and hits[0]["entity"]["n"] <= floor
stop.set()
t.join()
print(f"{deleted} upsert/flush/delete rounds, {searches} searches, {wrong} returned a row whose delete was already acknowledged")
