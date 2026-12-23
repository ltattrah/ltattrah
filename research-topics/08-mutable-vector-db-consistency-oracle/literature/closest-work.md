# Closest-work matrix — Topic 08

Beyond Static Recall: A Black-Box Consistency and Freshness Oracle for Mutable Vector Databases

**Status key.** `abstract` = venue, year and claim verified from the indexed record (SciSpace / OpenAlex, 2026-12-23); `full` = read in full with notes below; `seeded` = from the audit, not yet checked. The journal checklist needs at least five rows with an exact claim difference; rows marked ★ are the five the paper must position against first.

## A. Nearest neighbours: evaluation of vector databases under updates, filters, and restarts

| Work | Venue / year | What it claims | Method and data | Limitation it states or implies | Exact claim difference from this paper | Status |
|---|---|---|---|---|---|---|
| ★ Soni et al., *Vector Databases Under Realistic Workloads: Filtered Search, Churn, and Warm-Restart Behavior* | ICAISET 2026, doi 10.1109/icaiset66439.2026.11541794 | Filtered search amplifies tail latency at low selectivity; churn causes oscillatory memory/latency; warm-restart readiness is dominated by index reload | Systems evaluation of open-source VDBs on one laptop; filter-aware ground-truth oracle (bitmap restriction + FAISS flat) for recall@k under predicates | Measures recall, latency, memory, and readiness time; does not tag versions, does not classify discrepancies, treats restart as a performance event | **They ask how fast and how accurate under churn and restart; we ask whether acknowledged writes, deletes, and versions are honoured.** Their oracle yields a recall number; ours yields a per-item class (stale, ghost, lag, filter, durability) that is independent of approximation tolerance, plus a minimized failing history | abstract |
| ★ Wang et al., *CANDOR-Bench: Benchmarking In-Memory Continuous ANNS under Dynamic Open-World Streams* | PACMMOD / SIGMOD 2026, doi 10.1145/3786630 | No single ANNS algorithm sustains recall, throughput, and update efficiency under high-churn open-world streams; smaller batches improve freshness but cost accuracy | 12 datasets, 19 algorithms, built on Big-ANN-Benchmarks; drift and noise injection; concurrent query–update execution | Algorithm-level (in-memory libraries), recall/throughput metrics only; freshness is measured as recall against a moving ground truth | They benchmark *index algorithms* for recall and throughput under streams; we test *database systems* for contract violations, with filters, metadata upserts, restarts, and crashes that libraries do not model | abstract |
| Zeng et al., *CANDY: A Benchmark for Continuous ANNS with Dynamic Data Ingestion* | arXiv 2024 | Simpler baselines often beat complex dynamic indexes on recall and latency under continuous ingestion | AKNN algorithms under dynamic ingestion | Recall and latency only; no deletes-as-contract, no persistence | Same difference as CANDOR-Bench; CANDY is its predecessor | abstract |
| Simhadri et al., *Results of the Big ANN: NeurIPS'23 competition* | 2024 (arXiv), competition report | Streaming, filtered, OOD, and sparse tracks; streaming track scores recall under a fixed insert/delete runbook | Standardized datasets and runbooks | Recall against exact ground truth at checkpoints; a returned deleted id is only a recall loss, not a distinct failure | Our checkpoints also use exact ground truth, but version tags and the deleted set let us *name* why an item is wrong; the streaming runbook is a direct precedent for our history generator | abstract |
| Yamashita, Amagata, Matsui, *How Should We Evaluate Data Deletion in Graph-Based ANN Indexes?* | arXiv 2512.06200, Dec 2025 | Deletion methods in graph indexes fall into three formal classes; proposes metrics and Deletion Control for HNSW | Experimental framework on HNSW | Evaluates deletion *efficiency and accuracy*; assumes deletions are correctly applied | They ask how well an index recovers quality after deletion; we ask whether a system ever returns a deleted id (ghost), including after compaction or crash | abstract |
| Zhang, Fan, Li et al., *VecBench: A Controllable Benchmark for Filtered Vector Search* | PACMMOD 2026 | Existing filtered-search benchmarks use unrealistic data and random filters; proposes controllable generation and a unified metric | High-dimensional data, representative queries | Static data; performance under filters | Filter *performance* vs our filter *consistency* under metadata upserts (contract C5) | abstract |
| Yuan et al., *An Experimental Evaluation of Hybrid Querying on Vectors* | PVLDB 2025 | Unified comparison of 15 hybrid-query algorithms at 100M scale | Index construction and query performance | Static; performance | As above | abstract |
| Kang et al., *BigVectorBench* | PVLDB 2025 | Heterogeneous embeddings and compound queries are essential to evaluate VDBs | Benchmark suite | Performance; static | As above | abstract |

## B. Dynamic index mechanisms (subjects of study, not competitors)

| Work | Venue / year | What it claims | Exact claim difference from this paper | Status |
|---|---|---|---|---|
| Singh, Subramanya, Krishnaswamy et al., *FreshDiskANN* | arXiv 2021 | First graph ANN index reflecting updates in real time (StreamingMerge) without hurting search | Index-internal update mechanism; no black-box contract oracle across engines | abstract |
| Xu et al., *SPFresh* [24] | SOSP 2023 (audit ref) | In-place updates for billion-scale vector search | System; no oracle | seeded |
| Aden-Ali et al., *Quantization for Vector Search under Streaming Updates* [25] | arXiv 2025 | Formal dynamic data-dependent quantization with bounded disk I/O | Technique-level consistency for one component; our model is engine-independent and black-box | abstract |
| Guo et al., *Manu: A Cloud Native Vector DBMS* | PVLDB 2022 | WAL/binlog as backbone; MVCC and a **delta consistency model**; tunable consistency because "most vector applications do not require strong consistency" | Manu/Milvus *defines* the tunable contracts (Strong, Bounded, Session, Eventually) that our adapter column records; we test whether the advertised level is observable (so far not in Milvus Lite) | abstract |
| Ubis, *Updatable Balanced Index for Stable Streaming Similarity Search* | 2025 | Resolves conflicts from concurrent updates; higher accuracy and update throughput | Concurrency inside the index; motivates our Phase B concurrent histories | abstract |
| Shastakova, Liang, Ailamaki, *When Data and Queries Misalign* | 2026 | Streaming recall degradation is driven by data–query relationship shift | Explains recall drift; orthogonal to contract violations, useful to separate approximation drift from staleness | abstract |

## C. Filtered ANN algorithms (background for contract C5)

| Work | Venue / year | Exact claim difference | Status |
|---|---|---|---|
| Gollapudi/Karia et al., *Filtered-DiskANN* | WWW 2023 | Filtered search *performance* via label-aware graphs; one variant supports streaming inserts; no test of filter consistency under metadata change | abstract |
| Patel, Kraft, Guestrin et al., *ACORN* | SIGMOD 2024 (PACMMOD) | Predicate-agnostic HNSW traversal; performance | abstract |
| Li et al., *Attribute Filtering in ANN Search: An In-depth Experimental Study* | arXiv 2025 | Unified interface and taxonomy for 10 filtering algorithms; performance across selectivity | abstract |

## D. Black-box consistency checking (methodological lineage)

| Work | Venue / year | What it claims | Exact claim difference from this paper | Status |
|---|---|---|---|---|
| ★ Kingsbury and Alvaro, *Elle: Inferring Isolation Anomalies from Experimental Observations* | PVLDB 2020 | Sound, efficient inference of Adya-style anomalies from client-observed histories by choosing objects/operations so reads reveal version history | **Elle's trick is ours too: version-tagged writes make reads informative.** But Elle checks *transactional isolation* with exact reads; vector search returns an approximate top-k, so an exact history checker would flag every approximation. Our oracle adds the exact-snapshot reference, the tie group, and a separate approximation class so the tolerance-free rules stay sound | abstract |
| Huang et al., *PolySI*; Gu et al., *IsoVista*; Liu et al., *Plume*; Li et al., *Leopard*; Møldrup and Pavlogiannis, *AWDIT*; Donaldson et al., *Emme* | PVLDB 2023, PVLDB 2024, OOPSLA 2024, 2023/TKDE 2026, OOPSLA 2025, 2024 | Efficient, complete black-box checkers for SI, weak isolation, and predicate operations | Isolation levels over exact reads/writes; none covers approximate top-k, metadata filters, or restart/crash durability of acknowledged writes | abstract |
| Yang, Cui, Dou et al., *Detecting Isolation Anomalies in Relational DBMSs* (IsoRel) | PACMSE 2025 | Black-box isolation checking for complex SQL | Same as above | abstract |
| Cui, Dou et al., *Differentially Testing Database Transactions for Fun and Profit* (DT2) | ASE 2022 | Generates concurrent transactions and differentially tests DBMS transaction implementations | Concurrent histories + differential oracle for relational transactions; our Phase B concurrent mode will borrow the generation, but our oracle is snapshot-exact rather than differential | abstract |

## E. Database testing oracles (lineage for Topic 06 more than 08)

| Work | Venue / year | Exact claim difference | Status |
|---|---|---|---|
| Rigger and Su, *Query Partitioning* (TLP) [20]; *NoREC*; *PQS* | OOPSLA 2020 / FSE 2020 / OSDI 2020 | Metamorphic and reference-engine oracles for SQL logic bugs on static data; no mutation histories or durability | abstract |
| Song, Dou et al., *Differential Query Execution* (DQE) | ICSE 2023 | Logic bugs in UPDATE/DELETE via predicate-sharing queries; relational, exact | abstract |
| Jiang et al., *SQLxDiff* [21] | arXiv 2025 | Differential testing in emerging databases | seeded |

## Positioning sentence (draft)

Prior work measures how *fast* and how *accurately* vector databases answer under updates, filters, and restarts (Soni et al. 2026; CANDOR-Bench 2026; Big-ANN'23 streaming), or checks *transactional isolation* of exact reads from client histories (Elle and successors). Neither tells a user whether a returned neighbour is a legitimately approximate answer or a stale version, a deleted record, a filter violation, or a write lost across a restart. This paper supplies that classification, engine-independently, from version-tagged histories and snapshot-exact checkpoints, and reduces each violation to a developer-sized history.

## Claim–method–data–limitation notes

Full-read notes go here, one subsection per paper (target 25–40 by the end of the review). None read in full yet.
