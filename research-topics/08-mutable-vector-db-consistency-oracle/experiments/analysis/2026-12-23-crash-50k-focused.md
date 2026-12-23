SIGKILL and crash during rebuild, 50,000 vectors, dim 32, 1,000 ops, seed 1, crash every 200, crash during rebuild every 150. Run `20261223T152017-73df403c9338`, commit 355fa8f. Half of the queries target recent mutations, so recall is not comparable with uniform-query recall.

| engine | version | queries | mean recall | queries w/ violation | stale | ghost | lag | filter | durability | stops with unsynced writes | kills during rebuild |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reference+crash | n/a [child process, SIGKILL crashes] | 414 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/11 | 0 |
| faulty-ghost+crash | n/a [child process, SIGKILL crashes] | 414 | 0.9867 | 55 | 0 | 55 | 0 | 0 | 0 | 10/11 | 1 |
| faulty-stale+crash | n/a [child process, SIGKILL crashes] | 414 | 0.9872 | 30 | 30 | 0 | 0 | 0 | 0 | 10/11 | 1 |
| faulty-lag+crash | n/a [child process, SIGKILL crashes] | 414 | 0.9838 | 71 | 0 | 0 | 71 | 0 | 0 | 10/11 | 0 |
| faulty-filter+crash | n/a [child process, SIGKILL crashes] | 414 | 0.9976 | 6 | 0 | 0 | 0 | 6 | 0 | 10/11 | 3 |
| faulty-durability+crash | n/a [child process, SIGKILL crashes] | 414 | 0.9894 | 45 | 0 | 0 | 0 | 0 | 239 | 10/11 | 0 |
| chroma+crash | chromadb 1.5.9 (PersistentClient, HNSW) [child process, SIGKILL crashes] | 414 | 0.9923 | 0 | 0 | 0 | 0 | 0 | 0 | 10/11 | 0 |
| lancedb-ivfflat+crash | lancedb 0.42.1 (IVF_FLAT at rebuild, sqrt(n) partitions, nprobes=4) [child process, SIGKILL crashes] | 414 | 0.5543 | 0 | 0 | 0 | 0 | 0 | 0 | 10/11 | 5 |
| milvus-lite+crash | pymilvus 3.0.7 / milvus-lite 3.2.2 (Strong, FLAT) [child process, SIGKILL crashes] | 414 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/11 | 1 |
| sqlite-vec+crash | sqlite-vec 0.1.9 on SQLite 3.55.0 [child process, SIGKILL crashes] | 414 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/11 | 4 |

Exposure, from `miss_by_age.py`: exact top-k neighbours due and missed, by when the record was last written.

```
queries 414, with a mutated record due 116 (28%)
due                    initial 4020  synced 45  fresh 75
chroma                 initial 33 (0.8%)  synced 0 (0.0%)  fresh 0 (0.0%)
faulty-durability      initial 22 (0.5%)  synced 0 (0.0%)  fresh 0 (0.0%)
faulty-filter          initial 6 (0.1%)  synced 1 (2.2%)  fresh 3 (4.0%)
faulty-ghost           initial 54 (1.3%)  synced 1 (2.2%)  fresh 0 (0.0%)
faulty-lag             initial 35 (0.9%)  synced 1 (2.2%)  fresh 0 (0.0%)
faulty-stale           initial 28 (0.7%)  synced 3 (6.7%)  fresh 24 (32.0%)
lancedb-ivfflat        initial 1845 (45.9%)  synced 7 (15.6%)  fresh 0 (0.0%)
```
