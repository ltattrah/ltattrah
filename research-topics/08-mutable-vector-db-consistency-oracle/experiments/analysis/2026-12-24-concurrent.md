# Concurrent campaigns, 2026-12-24

Three writer threads, three reader threads and one maintenance thread (rebuild and flush every 0.25 s); 2,000 initial records, dim 16, k 10; seeds 1 to 3; 200 writes per writer. Rule: a result is flagged only if no valid order of the overlapping writes explains it. Counts are results flagged, not distinct bugs: one duplicated row is counted by every query that returns it.

The thread interleaving is not reproducible, so counts change from run to run. Controls and the serialized runs: commit 3f14f3d. Real engines with concurrent writers: 7cb0bd7, which differs only in the name of the output directory.

## Controls: every planted fault detected over three seeds, both clean engines clean

`faulty-nonmonotonic` was caught on seeds 2 and 3 only, and `faulty-torn-snapshot` gave 2 to 7 hits per seed. Zeros in those two columns are therefore weak evidence.

| engine | version | writes | reads | reads overlapping a write | reads with contested hit | reads with order constraint | call errors | ghost result | stale version | filter inconsistency | torn record | duplicate id | missing item | lost update | durability loss | non monotonic read | torn snapshot |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| reference | n/a | 1800 | 3763 | 3422 | 959 | 2105 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| faulty-approx | n/a | 1800 | 3680 | 3346 | 939 | 2034 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| faulty-ghost | n/a | 1800 | 3777 | 3435 | 954 | 2094 | 0 | 1367 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| faulty-stale | n/a | 1800 | 3803 | 3465 | 713 | 2125 | 0 | 0 | 4512 | 0 | 0 | 0 | 3417 | 25 | 25 | 0 | 0 |
| faulty-filter | n/a | 1800 | 3647 | 3317 | 834 | 2034 | 0 | 0 | 0 | 968 | 0 | 0 | 1254 | 0 | 0 | 0 | 0 |
| faulty-async | n/a | 1800 | 2624 | 1969 | 286 | 1373 | 0 | 260 | 1085 | 0 | 0 | 0 | 1815 | 0 | 0 | 0 | 0 |
| faulty-torn-record | n/a | 1800 | 3339 | 2790 | 601 | 1785 | 0 | 0 | 0 | 0 | 338 | 0 | 0 | 0 | 0 | 0 | 0 |
| faulty-torn-snapshot | n/a | 1800 | 1285 | 961 | 230 | 585 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 11 |
| faulty-duplicate | n/a | 1800 | 3593 | 3108 | 929 | 1883 | 0 | 1 | 0 | 0 | 0 | 104 | 0 | 0 | 0 | 17 | 0 |
| faulty-lost-update | n/a | 1800 | 3380 | 2859 | 424 | 1848 | 0 | 1456 | 3469 | 0 | 0 | 0 | 3448 | 294 | 0 | 0 | 0 |
| faulty-nonmonotonic | n/a | 1800 | 7568 | 7207 | 1410 | 4490 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 |

## Real engines, three concurrent writers

| engine | version | writes | reads | reads overlapping a write | reads with contested hit | reads with order constraint | call errors | ghost result | stale version | filter inconsistency | torn record | duplicate id | missing item | lost update | durability loss | non monotonic read | torn snapshot |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| chroma | chromadb 1.5.9 (PersistentClient, HNSW) | 1800 | 2239 | 1919 | 573 | 1142 | 0 | 0 | 0 | 2 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| chroma-smallsync | chromadb 1.5.9 (PersistentClient, HNSW, sync_threshold=20) | 1800 | 2221 | 1907 | 563 | 1191 | 0 | 0 | 0 | 4 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| milvus-lite | pymilvus 3.0.7 / milvus-lite 3.2.2 (Strong, FLAT) | 1800 | 2132 | 1832 | 645 | 1103 | 0 | 1 | 15 | 0 | 0 | 0 | 20 | 0 | 0 | 0 | 0 |
| sqlite-vec | sqlite-vec 0.1.9 on SQLite 3.55.0 | 1800 | 7963 | 7038 | 946 | 4607 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| lancedb | lancedb 0.42.1 (flat scan) | 1800 | 2325 | 2025 | 525 | 1147 | 76 | 0 | 0 | 0 | 0 | 167 | 0 | 2 | 0 | 0 | 0 |
| lancedb-ivfflat | lancedb 0.42.1 (IVF_FLAT at rebuild, sqrt(n) partitions, nprobes=4) | 1800 | 3283 | 2983 | 720 | 1738 | 49 | 0 | 0 | 0 | 0 | 78 | 0 | 0 | 0 | 0 | 0 |

The call errors for LanceDB are all compaction commit conflicts in the maintenance thread, which its message says to retry. No client write or query failed.

## Real engines, writes and flushes serialized, readers concurrent

| engine | version | writes | reads | reads overlapping a write | reads with contested hit | reads with order constraint | call errors | ghost result | stale version | filter inconsistency | torn record | duplicate id | missing item | lost update | durability loss | non monotonic read | torn snapshot |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| milvus-lite | pymilvus 3.0.7 / milvus-lite 3.2.2 (Strong, FLAT) | 1800 | 5026 | 4549 | 755 | 2910 | 0 | 3 | 7 | 0 | 0 | 0 | 14 | 0 | 0 | 0 | 0 |
| lancedb-ivfflat | lancedb 0.42.1 (IVF_FLAT at rebuild, sqrt(n) partitions, nprobes=4) | 1800 | 15575 | 8550 | 1021 | 9224 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Milvus Lite's README asks for serialized writes to a collection and says reads may be concurrent, so **only this table counts against Milvus Lite**, not the one above.

## What the violations are

| Engine | What a client sees | Standalone reproduction (`findings/`) | Cause | Known upstream? |
|---|---|---|---|---|
| Chroma 1.5.9 | `where={"state": "a"}` returns a record with metadata `{"state": "b"}` and the distance of its old vector; or an id with no metadata | `chroma_concurrent_filter.py`, one writer, 12 s each. Persistent 57 of 686 queries, in-memory 6 of 591, server 188 of 1,769. Same calls without overlap: 0 of 803 | **Confirmed in the source** (1.5.9 and main de23e66). `LocalExecutor::knn` in `rust/frontend/src/executor/local.rs` makes three separate reads: ids that match the filter from SQLite, distances from the HNSW index, then metadata from SQLite by id with `where_clause: None` | Two web searches found no matching issue. Not proof that none exists |
| Milvus Lite 3.2.2 | At consistency level Strong, a query returns overwritten or deleted records, or misses acknowledged ones, during a flush | `milvus_lite_flush_visibility.py`, one writer. 20 of 5,855 searches were behind, by up to 20 updates (one flush interval). Without flushes: 0 of 6,707 | **Confirmed.** `Collection._trigger_flush` swaps in an empty MemTable before the flushed segment is visible. `milvus_lite_flush_window.py` searches inside that window, without threads, and gets the old state every time | **Yes, and fixed on main the same day.** A maintainer named "flush visibility gaps" in issue 395 on 22 December; PR 407 (merged 24 December) fixes it: 0 of 6,878 searches on main, 25 of 6,854 on the release |
| Milvus Lite 3.2.2 **and main after PR 407** | A filtered query that overlaps the re-insert of a deleted id returns the old, deleted row | `milvus_lite_reinsert_ghost.py`, one writer: main 230 of 3,574 searches. Without a filter on main: 0 of 3,387 | **Confirmed.** The search copies MemTable rows and tombstones under two separate locks; an insert between them removes the tombstone. `milvus_lite_reinsert_window.py` shows it without threads. Taking the tombstones first gives 0 of 3,933 | Not found among its issues and pull requests |
| LanceDB 0.42.1 | Two overlapping upserts of the same absent id leave two rows; later upserts update both | `lancedb_duplicate_rows.py contend`: 311 of 311 pairs. Serial, or against compaction only: 0 | Both writers see no match and both insert | **Yes**: lancedb issue 2463, open since June 2025. A rediscovery |
| sqlite-vec 0.1.9 | Nothing found (0 in 7,963 reads, 7,038 of them overlapping a write) | | SQLite transactions | |

## Milvus Lite main, commit 031c07a (serialized writes, seeds 1 to 6)

| Build | Reads | Ghost | Stale | Missing |
|---|---|---|---|---|
| main | 9,755 | 2 | 0 | 0 |
| main, tombstones copied before rows | 10,468 | 0 | 0 | 0 |

With three concurrent writers, main gave 4 ghosts in 5,002 reads. All six ghosts are a deleted id being re-inserted during a filtered search. On the release, some ghosts in the tables above may have this cause rather than the flush. `milvus_lite_flush_window.py` is valid only for the release: main guards the window with a re-entrant lock, which a single thread passes.

## Chroma main, commit de23e66 (1.6.0, built from source)

The bug is still there: 150 of 662 and 144 of 684 queries in the script of the report draft, 0 of 952 without overlap. A campaign (seeds 1 to 3, 2,025 reads) gave 10 filter inconsistencies and 37 torn records.

## Limits

- Embedded builds on one machine. Nothing here says anything about Milvus or Qdrant servers. Qdrant's local mode is excluded because its documentation sends concurrent users to the server.
- Chroma's documentation (read from its repository) says the single-node system "can handle concurrent operations in parallel" and makes no promise about snapshots for `query`. We therefore call the result a contradiction of its own `where` clause, not a broken isolation guarantee.
- `missing_item` is checked only for engines that scan exactly.
- Checks are necessary conditions. A clean row means nothing was caught, not that the engine is linearizable.
