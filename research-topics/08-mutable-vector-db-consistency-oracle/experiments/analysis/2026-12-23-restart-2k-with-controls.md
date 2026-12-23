| engine | version | queries | mean recall | queries w/ violation | stale | ghost | lag | filter | durability | stops with unsynced writes | kills during rebuild |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reference | n/a | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| faulty-ghost | n/a | 818 | 0.9971 | 24 | 0 | 24 | 0 | 0 | 0 | 10/10 | 0 |
| faulty-stale | n/a | 818 | 0.9883 | 44 | 45 | 0 | 0 | 0 | 0 | 9/10 | 0 |
| faulty-lag | n/a | 818 | 0.9935 | 54 | 0 | 0 | 55 | 0 | 0 | 9/10 | 0 |
| faulty-filter | n/a | 818 | 0.9930 | 24 | 0 | 0 | 0 | 25 | 0 | 9/10 | 0 |
| faulty-durability | n/a | 818 | 0.9693 | 228 | 0 | 0 | 0 | 0 | 396 | 10/10 | 0 |
| chroma | chromadb 1.5.9 (PersistentClient, HNSW) | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| chroma-smallsync | chromadb 1.5.9 (PersistentClient, HNSW, sync_threshold=20) | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| lancedb | lancedb 0.42.1 (flat scan) | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| lancedb-ivfflat | lancedb 0.42.1 (IVF_FLAT at rebuild, sqrt(n) partitions, nprobes=4) | 818 | 0.8884 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| milvus-lite | pymilvus 3.0.7 / milvus-lite 3.2.2 (Strong, FLAT) | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| milvus-lite-eventually | pymilvus 3.0.7 / milvus-lite 3.2.2 (Eventually, FLAT) | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| qdrant-local | qdrant-client 1.21.0 (local mode) | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
| sqlite-vec | sqlite-vec 0.1.9 on SQLite 3.55.0 | 818 | 1.0000 | 0 | 0 | 0 | 0 | 0 | 0 | 10/10 | 0 |
