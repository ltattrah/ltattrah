# Closest-work matrix — Topic 08

Beyond Static Recall: A Black-Box Consistency and Freshness Oracle for Mutable Vector Databases

**Status key.** `full` = read in full with notes below. `partial` = relevant passages read in the paper's own text. `record` = the paper's own index record and abstract were fetched. `abstract` = based on a search excerpt; some venue names and details were filled in from memory and need checking. `snippet` = known only from a web-search summary. `seeded` = from the audit, not checked. Rows marked ★ are the ones to position against first.

**Two papers have been read in full so far.** For every other row the "claim difference" is an inference, in particular every statement that a paper does *not* do something. None may go into the manuscript until the row is `full`.

## A0. Nearest neighbours: testing vector databases for bugs

Added 2026-12-23 (second pass). The first pass missed this group entirely, and it is closer to this paper than group A.

| Work | Venue / year | What it claims | What must be checked in the full text | Status |
|---|---|---|---|---|
| ★ Huang (artifact author; full author list unknown), *Do Vector DBMSs Behave as Documented? Detecting Logic Bugs through Documentation-Based Behavioral Testing* (tool: TestVDB) | PVLDB **submission**, paper not seen; artifact doi 10.6084/m9.figshare.34876026, Nov 2026 | LLM agents derive rules from documentation and generate test scripts; Milvus, Qdrant, Weaviate. README: 81 issues, 44 confirmed by developers, 22 fixed | **Overlap: the documentation as contract.** Its ledger labels 50 issues true and 31 false positives; by our tally 28 of the 50 are invalid input accepted, 7 wrong results, 5 lost effects. In the parts read: no process kills, thread tests judged by errors and final count, no per-item version check. It judged milvus_020 (search overlapping a delete) a false positive, which our overlap rule also would. **Confirm against the paper** | partial (artifact) |
| ★ Wang et al., *VDBFuzz: Understanding and Detecting Crash Bugs in Vector Database Management Systems* | ICSE 2026, doi 10.1145/3744916.3773139; read as the author's PDF | Fuzzing with a crash oracle on 8 systems; 19 new bugs: 13 crashes, 6 exceptions | Complementary: it "currently only performs fuzzing for crash-related bugs", and names "an oracle for evaluating the correctness of vector search results" as future work (§6). In its study of 128 crash bugs, 8.6 % are data races and 4.7 % high concurrency | partial (most of the body) |
| ★ Xie et al., *Understanding Bugs in Vector Database Management Systems* | Internetware 2026, doi 10.1145/3834680.3834694; read as arXiv 2506.02617v1 | 1,463 confirmed bugs from 1,671 bug-fix PRs in 15 systems; 57.3 % functional failures; 31 root causes | A defect study, not a testing method: proposes no oracle. Insight 9 asks for tests covering "data updates and deletions to ensure index entries stay synchronized". See notes | full |
| ★ Wang et al., *Towards Reliable Vector Database Management Systems: A Software Testing Roadmap for 2030* | arXiv 2502.20812, 2025 | Four systems; incorrect behaviour is the largest class (43.0 %); ANN error bounds make boolean assertions ineffective | A roadmap, not a method. It names distinguishing "legitimate bugs and expected approximations" as an open direction, and `insert → query → delete → index rebuild` as a neglected high-risk sequence. **This paper answers both.** See notes | full |
| ★ Das et al., *Recall-Bounded Staleness* | arXiv 2610.15130, Oct 2026 | Index design that bounds the recall lost to inserts not yet merged, with a theorem | Staleness there is a recall loss inside one index by design; ours is an acknowledged write that a client cannot see. No testing oracle in the parts read. **Uses "staleness" differently: define the term early** | partial |
| *Ghost Vectors: Soft-Deleted Embeddings Remain Reconstructible in HNSW Vector Databases* | arXiv 2606.18497, 2026 | Deleted vectors remain readable in raw index files but are hidden by the query API | Storage-level privacy, not query-level ghosts. Consistent with our finding no ghosts through the API. **Our term "ghost result" may collide with theirs** | partial |
| *TriviumDB* | arXiv 2612.11517, 2026 | 360 SIGKILL trials on ext4 across three stacks: TriviumDB and single-file SQLite lost no acknowledged write and had no torn state; a split two-file SQLite setup was torn in 44/100 random and 20/20 boundary kills | Tests its own store and SQLite, not vector databases in general. Places kills at the commit boundary, which our random kills do not. States it does not cover power loss, as we do | partial |

## A. Evaluation of vector databases under updates, filters, and restarts

| Work | Venue / year | What it claims | Method and data | Limitation it states or implies | Exact claim difference from this paper | Status |
|---|---|---|---|---|---|---|
| ★ Soni et al., *Vector Databases Under Realistic Workloads: Filtered Search, Churn, and Warm-Restart Behavior* | ICAISET 2026, doi 10.1109/icaiset66439.2026.11541794 | Filtered search amplifies tail latency at low selectivity; churn causes oscillatory memory/latency; warm-restart readiness is dominated by index reload | Systems evaluation of open-source VDBs on one laptop; filter-aware ground-truth oracle (bitmap restriction + FAISS flat) for recall@k under predicates | Measures recall, latency, memory, and readiness time; does not tag versions, does not classify discrepancies, treats restart as a performance event | **They ask how fast and how accurate under churn and restart; we ask whether acknowledged writes, deletes, and versions are honoured.** Their oracle yields a recall number; ours yields a per-item class (stale, ghost, lag, filter, durability) that is independent of approximation tolerance, plus a minimized failing history | abstract |
| ★ Wang et al., *CANDOR-Bench: Benchmarking In-Memory Continuous ANNS under Dynamic Open-World Streams* | PACMMOD 4(1), Art. 16 (SIGMOD 2026), doi 10.1145/3786630; read as the author's PDF, CC BY 4.0 | No single ANNS algorithm sustains recall, throughput and update efficiency; concurrent throughput is bound by writes (O16); smaller batches cut staleness but cost throughput (O8) | 12 datasets, 19 in-memory algorithms; drift, noise, drop-tail queue. Concurrent mode (§4.3) uses a readers–writer lock per update batch unless the algorithm is safe by itself; without it, "we do not guarantee consistency" | Metrics are recall and QPS over time plus hardware counters (§5.1). The concurrency experiment (§5.4.4) "strictly enforces strong consistency" by locks or adapted snapshots and reports read QPS only. We found no statement of which state the true neighbours of an overlapping query are taken from | It *enforces* consistency in the harness and measures its cost; we *test* whether database systems provide it. No database is run; no payload filters, restarts or process kills in the sections read. §2.4 says of locking "such as those used in Milvus [48] and Qdrant [39]" that it is "effective in ensuring correctness". Our Qdrant finding qualifies this: index locks do not cover the later payload lookup | partial |
| Zeng et al., *CANDY: A Benchmark for Continuous ANNS with Dynamic Data Ingestion* | arXiv 2024 | Simpler baselines often beat complex dynamic indexes on recall and latency under continuous ingestion | AKNN algorithms under dynamic ingestion | Recall and latency; the paper states it "does not support dynamic deletion" | Same difference as CANDOR-Bench; CANDY is its predecessor | partial |
| ★ Simhadri et al., *Results of the Big ANN: NeurIPS'23 competition* | arXiv 2409.17424, 2024 | Streaming, filtered, OOD and sparse tracks; the streaming track scores recall over a fixed insert/delete/search runbook | 10M-vector slice, 1,280 batches | §2.3: "While in practice such indices must support concurrent operations, we allow the index to batch process one class of operations at a time for simplicity." Recall is computed against insertions minus deletions | **It names concurrent operation as the real setting and leaves it out; our concurrent mode tests exactly that.** A returned deleted id is only a recall loss there. The runbook is a precedent for our history generator | partial (streaming sections) |
| Yamashita, Amagata, Matsui, *How Should We Evaluate Data Deletion in Graph-Based ANN Indexes?* | arXiv 2512.06200, Dec 2025 (NeurIPS workshop) | Three deletion methods: logical, physical, rebuilding; proposes Deletion Control for HNSW | HNSW experiments: deletion latency, throughput, memory, accuracy | Measures the cost and accuracy of deletion. A text search finds no mention of concurrency | They ask how well an index recovers quality after deletion; we ask whether a system ever returns a deleted id | partial |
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
| ★ Kingsbury and Alvaro, *Elle: Inferring Isolation Anomalies from Experimental Observations* | PVLDB 2020; read as arXiv 2003.10554 | Infers Adya-style anomalies from client-observed histories, soundly. Relies on *recoverability*: each observed version maps to exactly one write | **Our version tags give the same property.** Differences: Elle checks transactions over exact reads and states "We omit predicates for simplicity" (§4.1), while a filtered top-k search is a predicate read whose answer may legitimately be incomplete. Our sound-but-incomplete stance follows theirs. It also cites Knossos and Porcupine, general linearizability checkers whose problem is NP-complete; we use necessary conditions per item instead | partial (intro, §2, §4) |
| Lee and Mathur, *Efficient Decrease-and-Conquer Linearizability Monitoring* | PACMPL 2025 | Faster linearizability checking for common data types | For exact data types; could replace our small-history exhaustive search | snippet |
| CLEANN-tree, lock-free augmented trees for low-dimensional k-NN | 2025 | A linearizable k-nearest-neighbour structure with inserts and deletes | Defines linearizable k-NN, the property we test in products; it builds a structure and is no test method | snippet |
| Rahman, *Recall-Bounded Durability for Graph-Based ANN Indexes* | Zenodo preprint, 2026 | Caps the top-k loss after a crash by a chosen bound; notes that ANN work rarely reports whether an acknowledged insert survives failure | Design for one index; supports our motivation for durability checks | abstract |
| Huang et al., *PolySI*; Gu et al., *IsoVista*; Liu et al., *Plume*; Li et al., *Leopard*; Møldrup and Pavlogiannis, *AWDIT*; Donaldson et al., *Emme* | PVLDB 2023, PVLDB 2024, OOPSLA 2024, 2023/TKDE 2026, OOPSLA 2025, 2024 | Efficient, complete black-box checkers for SI, weak isolation, and predicate operations | Isolation levels over exact reads/writes; none covers approximate top-k, metadata filters, or restart/crash durability of acknowledged writes | abstract |
| Yang, Cui, Dou et al., *Detecting Isolation Anomalies in Relational DBMSs* (IsoRel) | PACMSE 2025 | Black-box isolation checking for complex SQL | Same as above | abstract |
| Cui, Dou et al., *Differentially Testing Database Transactions for Fun and Profit* (DT2) | ASE 2022 | Generates concurrent transactions and differentially tests DBMS transaction implementations | Concurrent histories + differential oracle for relational transactions; our Phase B concurrent mode will borrow the generation, but our oracle is snapshot-exact rather than differential | abstract |

## E. Database testing oracles (lineage for Topic 06 more than 08)

| Work | Venue / year | Exact claim difference | Status |
|---|---|---|---|
| Rigger and Su, *Query Partitioning* (TLP) [20]; *NoREC*; *PQS* | OOPSLA 2020 / FSE 2020 / OSDI 2020 | Metamorphic and reference-engine oracles for SQL logic bugs on static data; no mutation histories or durability | abstract |
| Song, Dou et al., *Differential Query Execution* (DQE) | ICSE 2023 | Logic bugs in UPDATE/DELETE via predicate-sharing queries; relational, exact | abstract |
| Jiang et al., *SQLxDiff* [21] | arXiv 2025 | Differential testing in emerging databases | seeded |

## Positioning sentence (draft, not yet safe to use)

Rewritten 2026-12-24. Still provisional: the TestVDB paper and Soni et al. have not been read; CANDOR-Bench was read in part (§2–3, 4.3, 5.1–5.2, 5.4.4, deletions, 5.6).

Bug-finding work on vector databases detects crashes (VDBFuzz) or checks single documented behaviours with generated scripts (TestVDB, as far as its artifact shows). Benchmarks measure how *fast* and how *accurately* engines answer under updates (Soni et al. 2026; CANDOR-Bench 2026; Big-ANN'23 streaming). History checkers verify *transactional isolation* of exact reads (Elle and successors). None of them, as far as we have read, tells a user whether one returned neighbour is a legitimate approximation or a stale, deleted, filter-violating or torn record while writes are in flight. This paper supplies that classification from version-tagged histories, flags only what no valid order of operations can explain, and shows that it finds reproducible violations, in embedded engines and in a server with default settings, that sequential checks miss.

## Claim–method–data–limitation notes

One subsection per paper (target 25–40 by the end of the review).

### Xie et al., Understanding Bugs in VDBMSs (arXiv v1, read 2026-12-23)

- **Data.** 1,671 merged bug-fix PRs, 1,463 confirmed bugs, 15 systems including Milvus, Qdrant, Chroma, LanceDB, Weaviate. For Milvus and Vespa only the most recent 412 PRs. Artifact: figshare.com/s/00034c934612a54b8620 (not fetched).
- **Relevant root causes.** Counts are derived here from the paper's percentages, so they are approximate:

| Root cause | Share of its component | ≈ bugs | Share of all bugs |
|---|---|---|---|
| Index update not synchronized (stale entries) | 13.8 % of 58 index | 8 | 0.5 % |
| Filter abnormality | 3.2 % of 711 query | 23 | 1.6 % |
| Query state synchronization | 9.4 % of 711 query | 67 | 4.6 % |
| Query high-concurrency contention | 4.2 % of 711 query | 30 | 2.0 % |
| Storage high-concurrency contention | 29.1 % of 182 storage | 53 | 3.6 % |

- **Named examples.** Milvus PR 36149 (data not restored after a crash); pgvecto.rs PR 242 (unrecoverable after power loss).
- **What it means here.** Staleness and filter faults, which sequential histories target, are about 2 % of bugs. Concurrency and state-synchronization faults are about 10 %, though not all of those give wrong results. This is consistent with our sequential runs finding nothing, and argues for concurrent histories and server engines before more sequential runs.
- **Limits.** Categories are root causes, not our failure classes, so the mapping is ours. PRs were selected by keyword.

### Wang et al., Testing Roadmap for 2030 (arXiv v1, read 2026-12-23)

- **Data.** Milvus, Qdrant, Chroma, Weaviate. Incorrect behaviour 138 bugs (43.0 %), crash or hang 74 (23.1 %).
- **Oracle section (§4).** Lists three open routes. Metamorphic: hard to state "expected state consistency" for compound operations. Differential: a top-k difference is ambiguous between error margin and bug. Property-based: index rebuilding makes properties time-varying.
- **Our answer, if it holds up.** Version tags and an exact snapshot settle stale, deleted and filter-violating items without any tolerance, so only genuinely approximate misses stay ambiguous.
- **Limits.** It evaluates nothing, so it is a motivation source, not a baseline.
