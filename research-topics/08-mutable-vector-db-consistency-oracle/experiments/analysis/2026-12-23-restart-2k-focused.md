Restart, 2,000 vectors, dim 16, 1,000 ops, seeds 1 and 2, restart every 200. Run `20261223T152357-f1d383aa1f1d`, commit 355fa8f. Half of the queries target recent mutations, so recall is not comparable with uniform-query recall.

| engine | version | queries | mean recall | queries w/ violation | stale | ghost | lag | filter | durability | stops with unsynced writes | kills during rebuild |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reference | n/a | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| faulty-ghost | n/a | 780 | 0.9808 | 147 | 0 | 150 | 0 | 0 | 0 | 9/10 | 0 |
| faulty-stale | n/a | 780 | 0.9777 | 92 | 97 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| faulty-lag | n/a | 780 | 0.9838 | 127 | 0 | 0 | 130 | 0 | 0 | 10/10 | 0 |
| faulty-filter | n/a | 780 | 0.9901 | 41 | 0 | 0 | 0 | 42 | 0 | 10/10 | 0 |
| faulty-durability | n/a | 780 | 0.9638 | 244 | 0 | 0 | 0 | 0 | 435 | 10/10 | 0 |
| chroma | chromadb 1.5.9 (PersistentClient, HNSW) | 780 | 0.9999 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| chroma-smallsync | chromadb 1.5.9 (PersistentClient, HNSW, sync_threshold=20) | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| lancedb | lancedb 0.42.1 (flat scan) | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| lancedb-ivfflat | lancedb 0.42.1 (IVF_FLAT at rebuild, sqrt(n) partitions, nprobes=4) | 780 | 0.9174 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| milvus-lite | pymilvus 3.0.7 / milvus-lite 3.2.2 (Strong, FLAT) | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| milvus-lite-eventually | pymilvus 3.0.7 / milvus-lite 3.2.2 (Eventually, FLAT) | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| qdrant-local | qdrant-client 1.21.0 (local mode) | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| sqlite-vec | sqlite-vec 0.1.9 on SQLite 3.55.0 | 780 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |

Exposure, from `miss_by_age.py`: exact top-k neighbours due and missed, by when the record was last written.

```
queries 780, with a mutated record due 534 (68%)
due                    initial 6847  synced 828  fresh 125
chroma                 initial 1 (0.0%)  synced 0 (0.0%)  fresh 0 (0.0%)
faulty-durability      initial 95 (1.4%)  synced 18 (2.2%)  fresh 0 (0.0%)
faulty-filter          initial 37 (0.5%)  synced 21 (2.5%)  fresh 19 (15.2%)
faulty-ghost           initial 127 (1.9%)  synced 20 (2.4%)  fresh 3 (2.4%)
faulty-lag             initial 66 (1.0%)  synced 8 (1.0%)  fresh 0 (0.0%)
faulty-stale           initial 71 (1.0%)  synced 54 (6.5%)  fresh 48 (38.4%)
lancedb-ivfflat        initial 561 (8.2%)  synced 86 (10.4%)  fresh 0 (0.0%)
```
