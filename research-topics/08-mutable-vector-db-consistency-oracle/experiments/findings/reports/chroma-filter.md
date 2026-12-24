<!-- Draft. Post at https://github.com/chroma-core/chroma/issues/new/choose with the "Bug Report" template. The headings below are its fields. -->

# Title: [Bug]: query with `where` returns records that do not match the filter while they are being upserted or deleted

## What happened?

When a query overlaps an `upsert` of a record, it can return that record with metadata that contradicts the query's own `where` clause. The distance still belongs to the record's old embedding, so the result mixes two versions and describes a state that never existed.

In the script below, one thread moves record `x` between two complete states with single `upsert` calls: `{"state": "a"}` at `[0, 0]` and `{"state": "b"}` at `[9, 9]`. The main thread queries `[0, 0]` with `where={"state": "a"}`.

**Expected:** `x` comes back in state `a`, or not at all.

**Actual:** `x` often comes back with `{"state": "b"}` and distance 0.0. The embedding stored with state `b` is at distance 162.

```python
import tempfile, threading, time
import chromadb

col = chromadb.PersistentClient(path=tempfile.mkdtemp()).create_collection("repro")
col.add(ids=[f"f{i}" for i in range(500)], embeddings=[[3 + i / 500, 0.0] for i in range(500)], metadatas=[{"state": "a"}] * 500)
stop = threading.Event()

def writer():  # the only writer: moves record "x" between two complete states
    while not stop.is_set():
        col.upsert(ids=["x"], embeddings=[[0.0, 0.0]], metadatas=[{"state": "a"}])
        col.upsert(ids=["x"], embeddings=[[9.0, 9.0]], metadatas=[{"state": "b"}])

t = threading.Thread(target=writer)
t.start()
queries = wrong = 0
example = None
end = time.time() + 15
while time.time() < end:
    r = col.query(query_embeddings=[[0.0, 0.0]], n_results=3, where={"state": "a"}, include=["metadatas", "distances"])
    queries += 1
    for id_, meta, dist in zip(r["ids"][0], r["metadatas"][0], r["distances"][0]):
        if meta is None or meta["state"] != "a":
            wrong += 1
            example = example or (id_, meta, dist)
stop.set()
t.join()
print(f"chromadb {chromadb.__version__}: {wrong} of {queries} queries with where={{'state': 'a'}} returned a non-matching record, e.g. {example}")
```

| Client | Queries that returned a non-matching record |
|---|---|
| `PersistentClient`, script above | 108 of 869, and 110 of 878 in a second run |
| `HttpClient` with `chroma run`, same test for 12 s | 176 of 1,594 |
| `PersistentClient`, same calls one after another | 0 of 834 |

There is a similar effect with `delete`. If the writer alternates `upsert(state a)` and `delete`, a query that overlaps the delete can return `x` with metadata `None` (169 of 882 queries).

It looks as if the filter and the distances are computed first and the metadata is read afterwards, without a common snapshot. That is a guess from the behaviour; I have not traced it in the source.

This matters where `where` separates data, for example by user or status, because a caller can receive metadata its filter should have excluded. If concurrent reads and writes are not meant to give consistent results, a note in the documentation would help.

I searched the existing issues and found no report of this.

## Versions

Chroma 1.5.9 (latest on PyPI), Python 3.13.18, Linux x86_64 (glibc 2.39)

## Relevant log output

```
chromadb 1.5.9: 108 of 869 queries with where={'state': 'a'} returned a non-matching record, e.g. ('x', {'state': 'b'}, 0.0)
```
