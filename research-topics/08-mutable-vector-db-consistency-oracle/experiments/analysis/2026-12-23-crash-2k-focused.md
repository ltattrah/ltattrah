SIGKILL and crash during rebuild, 2,000 vectors, dim 16, 1,000 ops, seeds 1 and 2, crash every 200, crash during rebuild every 300. Run `20261223T152441-a8545e4946f1`, commit 355fa8f. Half of the queries target recent mutations, so recall is not comparable with uniform-query recall.

| engine | version | queries | mean recall | queries w/ violation | stale | ghost | lag | filter | durability | stops with unsynced writes | kills during rebuild |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reference+crash | n/a [child process, SIGKILL crashes] | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 0 |
| faulty-ghost+crash | n/a [child process, SIGKILL crashes] | 780 | 0.9808 | 147 | 0 | 150 | 0 | 0 | 0 | 13/16 | 1 |
| faulty-stale+crash | n/a [child process, SIGKILL crashes] | 780 | 0.9777 | 92 | 97 | 0 | 0 | 0 | 0 | 14/16 | 2 |
| faulty-lag+crash | n/a [child process, SIGKILL crashes] | 780 | 0.9838 | 127 | 0 | 0 | 130 | 0 | 0 | 14/16 | 0 |
| faulty-filter+crash | n/a [child process, SIGKILL crashes] | 780 | 0.9901 | 41 | 0 | 0 | 0 | 42 | 0 | 14/16 | 2 |
| faulty-durability+crash | n/a [child process, SIGKILL crashes] | 780 | 0.9524 | 297 | 0 | 0 | 0 | 0 | 716 | 14/16 | 0 |
| chroma+crash | chromadb 1.5.9 (PersistentClient, HNSW) [child process, SIGKILL crashes] | 780 | 0.9996 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 0 |
| chroma-smallsync+crash | chromadb 1.5.9 (PersistentClient, HNSW, sync_threshold=20) [child process, SIGKILL crashes] | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 1 |
| lancedb+crash | lancedb 0.42.1 (flat scan) [child process, SIGKILL crashes] | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 5 |
| lancedb-ivfflat+crash | lancedb 0.42.1 (IVF_FLAT at rebuild, sqrt(n) partitions, nprobes=4) [child process, SIGKILL crashes] | 780 | 0.9063 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 5 |
| milvus-lite+crash | pymilvus 3.0.7 / milvus-lite 3.2.2 (Strong, FLAT) [child process, SIGKILL crashes] | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 1 |
| milvus-lite-eventually+crash | pymilvus 3.0.7 / milvus-lite 3.2.2 (Eventually, FLAT) [child process, SIGKILL crashes] | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 2 |
| qdrant-local+crash | qdrant-client 1.21.0 (local mode) [child process, SIGKILL crashes] | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 0 |
| sqlite-vec+crash | sqlite-vec 0.1.9 on SQLite 3.55.0 [child process, SIGKILL crashes] | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 4 |

Exposure, from `miss_by_age.py`: exact top-k neighbours due and missed, by when the record was last written.

```
queries 780, with a mutated record due 534 (68%)
due                    initial 6847  synced 828  fresh 125
chroma                 initial 3 (0.0%)  synced 0 (0.0%)  fresh 0 (0.0%)
faulty-durability      initial 129 (1.9%)  synced 15 (1.8%)  fresh 0 (0.0%)
faulty-filter          initial 37 (0.5%)  synced 21 (2.5%)  fresh 19 (15.2%)
faulty-ghost           initial 127 (1.9%)  synced 20 (2.4%)  fresh 3 (2.4%)
faulty-lag             initial 66 (1.0%)  synced 8 (1.0%)  fresh 0 (0.0%)
faulty-stale           initial 71 (1.0%)  synced 54 (6.5%)  fresh 48 (38.4%)
lancedb-ivfflat        initial 650 (9.5%)  synced 85 (10.3%)  fresh 0 (0.0%)
```
