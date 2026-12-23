| engine | version | queries | mean recall | queries w/ violation | stale | ghost | lag | filter | durability | stops with unsynced writes | kills during rebuild |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reference+crash | n/a [child process, SIGKILL crashes] | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 0 |
| faulty-ghost+crash | n/a [child process, SIGKILL crashes] | 818 | 0.9971 | 24 | 0 | 24 | 0 | 0 | 0 | 14/16 | 0 |
| faulty-stale+crash | n/a [child process, SIGKILL crashes] | 818 | 0.9883 | 44 | 45 | 0 | 0 | 0 | 0 | 13/16 | 1 |
| faulty-lag+crash | n/a [child process, SIGKILL crashes] | 818 | 0.9935 | 54 | 0 | 0 | 55 | 0 | 0 | 13/16 | 0 |
| faulty-filter+crash | n/a [child process, SIGKILL crashes] | 818 | 0.9930 | 24 | 0 | 0 | 0 | 25 | 0 | 13/16 | 3 |
| faulty-durability+crash | n/a [child process, SIGKILL crashes] | 818 | 0.9599 | 281 | 0 | 0 | 0 | 0 | 642 | 14/16 | 0 |
| chroma+crash | chromadb 1.5.9 (PersistentClient, HNSW) [child process, SIGKILL crashes] | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 0 |
| chroma-smallsync+crash | chromadb 1.5.9 (PersistentClient, HNSW, sync_threshold=20) [child process, SIGKILL crashes] | 818 | 0.9999 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 0 |
| lancedb+crash | lancedb 0.42.1 (flat scan) [child process, SIGKILL crashes] | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 6 |
| lancedb-ivfflat+crash | lancedb 0.42.1 (IVF_FLAT at rebuild, sqrt(n) partitions, nprobes=4) [child process, SIGKILL crashes] | 818 | 0.8796 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 6 |
| milvus-lite+crash | pymilvus 3.0.7 / milvus-lite 3.2.2 (Strong, FLAT) [child process, SIGKILL crashes] | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 2 |
| milvus-lite-eventually+crash | pymilvus 3.0.7 / milvus-lite 3.2.2 (Eventually, FLAT) [child process, SIGKILL crashes] | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 2 |
| qdrant-local+crash | qdrant-client 1.21.0 (local mode) [child process, SIGKILL crashes] | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 1 |
| sqlite-vec+crash | sqlite-vec 0.1.9 on SQLite 3.55.0 [child process, SIGKILL crashes] | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 14/16 | 4 |
