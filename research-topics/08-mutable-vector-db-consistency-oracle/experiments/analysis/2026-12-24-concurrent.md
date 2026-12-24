# Concurrent campaigns, 2026-12-24

Three writer threads, three reader threads and one maintenance thread (rebuild and flush every 0.25 s); 2,000 initial records, dim 16, k 10; seeds 1 to 3; 200 writes per writer. Rule: a result is flagged only if no valid order of the overlapping writes explains it. All tables: commit a5afa41. They replace the tables of the same morning, which used weaker controls and counted a short result once per matching item.

Counts are flagged results, not distinct bugs. The interleaving is not reproducible, so counts change from run to run.

## Controls: every planted fault detected on every seed, both clean engines clean

| engine | version | writes | reads | reads overlapping a write | reads with contested hit | reads with order constraint | call errors | ghost result | stale version | filter inconsistency | torn record | duplicate id | missing item | lost update | durability loss | non monotonic read | torn snapshot |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| reference | n/a | 1800 | 3477 | 3158 | 983 | 1931 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| faulty-approx | n/a | 1800 | 3550 | 3227 | 911 | 1967 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| faulty-ghost | n/a | 1800 | 3547 | 3225 | 990 | 2013 | 0 | 1426 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| faulty-stale | n/a | 1800 | 3483 | 3169 | 733 | 1904 | 0 | 0 | 4291 | 0 | 0 | 0 | 3205 | 29 | 29 | 0 | 0 |
| faulty-filter | n/a | 1800 | 3450 | 3129 | 853 | 1879 | 0 | 0 | 0 | 910 | 0 | 0 | 1118 | 0 | 0 | 0 | 0 |
| faulty-async | n/a | 1800 | 2331 | 1812 | 306 | 1235 | 0 | 296 | 1017 | 0 | 0 | 0 | 1610 | 0 | 0 | 0 | 0 |
| faulty-torn-record | n/a | 1800 | 2917 | 2493 | 541 | 1573 | 0 | 0 | 0 | 0 | 310 | 0 | 0 | 0 | 0 | 0 | 0 |
| faulty-torn-snapshot | n/a | 1800 | 583 | 283 | 132 | 178 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 42 |
| faulty-duplicate | n/a | 1800 | 3425 | 2997 | 907 | 1842 | 0 | 2 | 0 | 0 | 0 | 88 | 0 | 0 | 0 | 14 | 0 |
| faulty-lost-update | n/a | 1800 | 2964 | 2456 | 388 | 1569 | 0 | 1233 | 3190 | 0 | 0 | 0 | 3333 | 277 | 0 | 0 | 0 |
| faulty-nonmonotonic | n/a | 1800 | 14697 | 14392 | 3073 | 8948 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 66 | 0 |

Two controls were too weak in the first version (one was missed on one seed of three). Their race windows are now longer: 18 to 30 hits per seed for `faulty-nonmonotonic`, 13 to 15 for `faulty-torn-snapshot`. The extra classes that `faulty-duplicate` triggers are true effects: in six runs, all 71 returned the leftover old copy.

## Real engines, three concurrent writers

| engine | version | writes | reads | reads overlapping a write | reads with contested hit | reads with order constraint | call errors | ghost result | stale version | filter inconsistency | torn record | duplicate id | missing item | lost update | durability loss | non monotonic read | torn snapshot |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| chroma | chromadb 1.5.9 (PersistentClient, HNSW) | 1800 | 2238 | 1935 | 589 | 1169 | 0 | 0 | 0 | 3 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| chroma-smallsync | chromadb 1.5.9 (PersistentClient, HNSW, sync_threshold=20) | 1800 | 2263 | 1949 | 573 | 1173 | 0 | 0 | 0 | 4 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| chroma-server | chromadb 1.5.9 (chroma run, HTTP client, HNSW) | 1800 | 2156 | 1856 | 819 | 1134 | 1 | 0 | 0 | 6 | 13 | 0 | 0 | 0 | 0 | 0 | 0 |
| qdrant-server | qdrant server 1.21.0 (exact search, aggressive optimizer) | 1800 | 3415 | 3093 | 930 | 1900 | 0 | 0 | 0 | 5 | 16 | 0 | 4 | 0 | 0 | 0 | 0 |
| qdrant-server-hnsw | qdrant server 1.21.0 (HNSW search, aggressive optimizer) | 1800 | 3363 | 3044 | 902 | 1881 | 0 | 0 | 0 | 8 | 19 | 0 | 0 | 0 | 0 | 0 | 0 |
| sqlite-vec | sqlite-vec 0.1.9 on SQLite 3.55.0 | 1800 | 7244 | 5573 | 804 | 3870 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| lancedb | lancedb 0.42.1 (flat scan) | 1800 | 1857 | 1557 | 461 | 942 | 102 | 0 | 0 | 0 | 0 | 88 | 0 | 3 | 0 | 0 | 0 |
| lancedb-ivfflat | lancedb 0.42.1 (IVF_FLAT at rebuild, sqrt(n) partitions, nprobes=4) | 1800 | 3211 | 2911 | 680 | 1677 | 60 | 0 | 0 | 0 | 0 | 93 | 0 | 2 | 0 | 0 | 0 |

LanceDB's call errors are compaction commit conflicts in the maintenance thread, which its message says to retry. `chroma-server` had one failed call.

## Real engines, writes and flushes serialized, readers concurrent

| engine | version | writes | reads | reads overlapping a write | reads with contested hit | reads with order constraint | call errors | ghost result | stale version | filter inconsistency | torn record | duplicate id | missing item | lost update | durability loss | non monotonic read | torn snapshot |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| milvus-lite | pymilvus 3.0.7 / milvus-lite 3.2.2 (Strong, FLAT) | 1800 | 4802 | 4237 | 783 | 2766 | 0 | 3 | 4 | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 0 |
| lancedb | lancedb 0.42.1 (flat scan) | 1800 | 14721 | 10928 | 1140 | 8592 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| lancedb-ivfflat | lancedb 0.42.1 (IVF_FLAT at rebuild, sqrt(n) partitions, nprobes=4) | 1483 | 16126 | 7248 | 833 | 9361 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| milvus-lite, main 031c07a | pymilvus 3.0.7 / milvus-lite main (Strong, FLAT) | 1800 | 5096 | 4578 | 772 | 2975 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Milvus Lite's README asks for serialized writes and allows concurrent reads, so it is judged only here. `lancedb-ivfflat` reached the 20 s limit before all writes were done.

## What the violations are

| # | Engine | What a client sees | Standalone reproduction (`findings/`) | Cause | Known upstream? |
|---|---|---|---|---|---|
| 1 | **Qdrant server 1.21.0**, default settings | A filtered search returns a point whose payload contradicts the filter, with the old score; or fewer than `limit` points during a delete | `qdrant_server_torn_result.py`, one writer: 495 of 3,654 searches; short results 568 of 3,774. Serial: 0 of 2,390 | **Confirmed in the source.** Payloads are looked up by id after the search, without a snapshot. Same logic on `dev` 6bb8fde (read, not run) | Mechanism described in PR 12102, a performance change closed unmerged. No report found of the effect on filtered results |
| 2 | **Chroma 1.5.9** (embedded and server) and main de23e66 | A filtered query returns a record whose metadata contradicts the filter, or is `None`, with the old distance | `chroma_concurrent_filter.py`, one writer: embedded 57 of 686, server 188 of 1,769, serial 0 of 803. Main: 150 of 662 with the report script, serial 0 of 952 | **Confirmed in the source.** `LocalExecutor::knn` reads matching ids, distances and metadata in three steps without a snapshot | No report found |
| 3 | **Milvus Lite 3.2.2** and main 031c07a | A filtered search that overlaps the re-insert of a deleted id returns the deleted row | `milvus_lite_reinsert_ghost.py`, one writer: main 230 of 3,574 | **Confirmed**, and without threads in `milvus_lite_reinsert_window.py`. Rows and tombstones are copied under two separate locks. Copying tombstones first: 0 of 3,933, and 0 in a campaign of 10,468 reads | No report found |
| 4 | Milvus Lite 3.2.2 | A search during a flush returns overwritten or deleted rows | `milvus_lite_flush_visibility.py`: 25 of 6,854; main 0 of 6,878; no flushes 0 of 6,707 | **Confirmed** (`milvus_lite_flush_window.py`, valid only for the release) | **Yes**, named in issue 395 and fixed by PR 407 on 24 December |
| 5 | LanceDB 0.42.1 | Two overlapping upserts of the same absent id leave two rows | `lancedb_duplicate_rows.py contend`: 311 of 311 pairs; serial 0 | Both writers see no match and both insert | **Yes**, lancedb issue 2463 |
| | sqlite-vec 0.1.9 | Nothing found | | SQLite transactions | |

**One pattern explains 1, 2 and 3:** a filtered search is built from several reads that do not share a snapshot. Two unrelated servers have the same search-then-fetch design.

## Crash check of the server engines

One seed, 1,000 records, 600 operations, SIGKILL every 120 operations plus kills during rebuild: `qdrant-server` and `chroma-server` had 0 violations in 238 queries, with unsynced writes at 8 of 8 stops. The planted durability fault gave 271 findings in the same run. The server process dies with the adapter, so these are real server crashes.

## What the engines promise

- **Qdrant**: with `wait=true` the call "returns only after the update has been applied and is visible in search results". Nothing found on what one search observes while points change.
- **Chroma**: the single-node system "can handle concurrent operations in parallel". Nothing found on snapshots for `query`.
- So findings 1 and 2 contradict the query's own filter. They do not break a documented isolation level, and the paper must say so.

## Limits

- One machine, single-node servers, small collections. The Milvus server was not tested: it needs Docker, which is not available here.
- Qdrant was built with link-time optimization off, and the campaign (not the standalone script) uses low optimizer thresholds. Chroma main was also built without it.
- Qdrant's local mode is excluded: its documentation sends concurrent users to the server.
- `missing_item` is checked only for exact search. A short result counts once per query.
- The checks are necessary conditions. A clean row means nothing was caught, not that the engine is linearizable.
