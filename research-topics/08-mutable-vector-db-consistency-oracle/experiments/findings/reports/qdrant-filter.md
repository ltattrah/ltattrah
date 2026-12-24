<!-- Draft. Post at https://github.com/qdrant/qdrant/issues/new/choose with the "Bug report" template. The headings below are its sections. -->

# Title: Filtered search returns points that contradict the filter, or too few points, when it overlaps an upsert or delete

## Current Behavior

When a search overlaps an upsert of a point, it can return that point with a payload that contradicts the search's own filter. The score still belongs to the old vector, so the result mixes two versions of the point.

When a search overlaps a delete, it can return fewer than `limit` points although many more match.

This happens on a single node with default settings, one writer and `wait=true`.

## Steps to Reproduce

Start a server on port 6333 and run the script. One thread moves point 1 between two complete states with single upserts: `{"state": "a"}` at `[0, 0]` and `{"state": "b"}` at `[9, 9]`. The main thread searches near `[0, 0]` with the filter `state = "a"`.

```python
import threading, time
from qdrant_client import QdrantClient, models as m

URL = "http://127.0.0.1:6333"
c, w = QdrantClient(url=URL), QdrantClient(url=URL)
if c.collection_exists("repro"):
    c.delete_collection("repro")
c.create_collection("repro", vectors_config=m.VectorParams(size=2, distance=m.Distance.EUCLID))
c.upsert("repro", [m.PointStruct(id=i, vector=[3 + i / 500, 0.0], payload={"state": "a"}) for i in range(100, 600)], wait=True)
stop = threading.Event()

def writer():  # the only writer: moves point 1 between two complete states
    while not stop.is_set():
        w.upsert("repro", [m.PointStruct(id=1, vector=[0.0, 0.0], payload={"state": "a"})], wait=True)
        w.upsert("repro", [m.PointStruct(id=1, vector=[9.0, 9.0], payload={"state": "b"})], wait=True)

t = threading.Thread(target=writer)
t.start()
only_a = m.Filter(must=[m.FieldCondition(key="state", match=m.MatchValue(value="a"))])
queries = wrong = 0
example = None
end = time.time() + 15
while time.time() < end:
    points = c.query_points("repro", query=[0.0, 0.0], limit=3, query_filter=only_a, with_payload=True).points
    queries += 1
    for p in points:
        if p.payload["state"] != "a":
            wrong += 1
            example = example or (p.id, p.score, p.payload)
stop.set()
t.join()
print(f"qdrant {c.info().version}: {wrong} of {queries} searches for state=a returned a point with another state, e.g. {example}")
```

| Test (v1.21.0) | Result |
|---|---|
| Script above, 15 s, two runs | 546 of 4,454 and 523 of 4,310 searches returned the point with `state = "b"` and score 0.0 |
| Same calls one after another | 0 of 2,390 |
| Writer alternates upsert and delete of point 1; 500 other points match | 568 of 3,774 searches with `limit=3` returned fewer than 3 points |

## Expected Behavior

Point 1 is returned in state `a`, or not at all. If other points match, `limit` points are returned.

If this is a known trade-off, a note in the documentation would help. I found statements that an acknowledged write is visible to searches, but none on what one search may observe while points change.

## Possible Solution

Read payloads from the segment and offset that the search found, or re-check the filter and version when filling and search again if points were dropped. #12102 took the first approach for performance and was closed without merging. Its description notes that a read by id "differs when an update lands between search and fill". This issue is about the visible effect of that difference on filtered results.

## Context (Environment)

Qdrant v1.21.0, built from the release tag with LTO off; qdrant-client 1.21.0; Python 3.13.18; Linux x86_64; single node, default configuration.

## Detailed Description

`LocalShard::fill_with_payload_or_vectors` in `lib/collection/src/shards/local_shard/query.rs` runs after the search. It looks points up by id with `SegmentsSearcher::retrieve`, which returns the newest copy. It does not compare versions or re-apply the filter, and it drops points it no longer finds. The `dev` branch at 6bb8fde has the same logic; I read that code but did not run it.
