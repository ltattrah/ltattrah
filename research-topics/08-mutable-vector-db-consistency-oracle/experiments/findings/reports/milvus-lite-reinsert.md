<!-- Draft. Post at https://github.com/milvus-io/milvus-lite/issues/new (the project has no template). The first line below is the title. -->

# Search overlapping a re-insert of a deleted id returns the old, deleted row (still on main after #407)

### What happens

If a search runs while a previously deleted id is being inserted again, it can return the **old** row, whose delete was acknowledged before the search started. This happens at consistency level Strong, with a single writer and one concurrent reader, so writes are serialized as the README asks.

Expected: the search returns either no row for that id, or the new row.

It is separate from the flush visibility gap mentioned in #395. #407 fixes that one in my tests, but not this one.

### Reproduction

The writer repeats upsert, flush, delete on one id. The reader counts rows whose delete had already been acknowledged when the search began.

```python
import tempfile, threading, time
from pymilvus import DataType, MilvusClient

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

deleted = 0  # highest n whose delete was acknowledged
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
end = time.time() + 20
while time.time() < end:
    floor = deleted
    hits = c.search("repro", data=[[0.0, 0.0]], limit=1, filter="n >= 0", output_fields=["n"], consistency_level="Strong")[0]
    searches += 1
    wrong += bool(hits) and hits[0]["id"] == 1 and hits[0]["entity"]["n"] <= floor
stop.set()
t.join()
print(f"{wrong} of {searches} searches returned a row whose delete was already acknowledged")
```

| Version | Wrong results |
|---|---|
| main at 031c07a (includes #407) | 230 of 3,574 |
| 3.2.2 from PyPI (also has the flush gap) | 267 of 4,121 |
| main with the reordering below | 0 of 3,933 |

On main without a filter I saw 0 of 3,387, probably because evaluating the filter widens the window.

### Cause

`execute_search_with_index` (`milvus_lite/search/executor_indexed.py`) reads the MemTable twice, under two separate lock acquisitions:

1. `memtable.to_search_snapshot(...)` takes the live rows.
2. Later, after the filter is evaluated, `memtable.delete_index_snapshot()` takes the tombstones.

`MemTable.apply_insert` removes the tombstone of the id it inserts. If that insert lands between 1 and 2, the search has neither the new row nor the tombstone, so the old row in the segment looks live.

### Possible fix

Taking the tombstones before the rows removed the problem in the test above. Returning both from one locked call would be more robust. `assembler.py` and `bitmap.py` appear to follow the same rows-then-tombstones order; I have not tested those paths.

### Environment

milvus-lite 3.2.2 and main at 031c07a, pymilvus 3.0.7, Python 3.13.18, Linux x86_64
