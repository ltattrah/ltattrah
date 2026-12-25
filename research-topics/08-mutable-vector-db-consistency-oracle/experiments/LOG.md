# Lab log — Topic 08

## 2026-09-15 — Day 1: oracle skeleton, classifier validation, first engine runs

**Built.** `vdbo/` package: version-tagged history generator (deterministic from seed), logical snapshot, exact top-k with a documented tie rule, six-class discrepancy classifier, reference engine, five single-fault engines plus an approximate one, adapters for Qdrant local, Chroma, LanceDB (flat and IVF_FLAT), a SIGKILL crash harness, a ddmin reducer, and `campaign.py`. `tests/test_oracle.py` (9 tests) passes.

**Two classifier refinements found by fault injection, both now in the semantic model (§4–5):**

1. A buffered-write engine (`faulty-lag`) also delays deletes and upserts. Before its flush a deleted id is still returned and an upserted id carries the old version. Under its advertised eventual semantics these are *visibility lag of the delete/upsert*, not ghost/stale violations, provided a flush resolves them. Rules 2 and 5 encode this.
2. A nondeterministic approximate engine (`faulty-approx`) can return a missing item on the re-query after flush by chance, which looked like visibility lag. The protocol now needs a repeat query *before* the flush; lag is declared only if the discrepancy is stable pre-flush and resolved post-flush.

**Harness lesson.** The first reference engine kept its "disk" in process memory, so SIGKILL wiped it and produced 205 durability findings. That was the harness, not a finding. The reference engine now writes an atomic, fsynced pickle on every acknowledged write.

**Engine runs (sequential histories, 1k vectors, dim 16, k 10, three mutation intensities, clean restarts every 200 ops):** Qdrant local, Chroma, LanceDB flat, LanceDB IVF_FLAT all show **zero contract violations**; recall 1.0 except Chroma 0.9985 at intensity 0.9 (HNSW approximation). SIGKILL crashes every 120 ops at 600 vectors: also zero violations on all four.

**Interpretation.** Negative so far, but the histories are small, sequential, and the engines are embedded/local modes. Gate 2 (Day 60) is the decision point, not today. Highest-yield next probes: (a) scale to 100k with Chroma's HNSW and LanceDB IVF where deletes and unindexed rows interact with index rebuilds; (b) concurrent writers; (c) crash *during* a rebuild/compaction rather than between ops; (d) Chroma `hnsw:sync_threshold` and batch-size settings that change when the index is persisted; (e) server-mode Qdrant and one more engine (Milvus Lite or SQLite-vec) to reach the four-engine requirement with production code paths.

## 2026-09-16 — Day 2: five engines, crash-during-rebuild, first scale run

**Built.** Adapters for Milvus Lite (`Strong` and `Eventually` consistency, `flush` = segment seal, `rebuild` = `compact`) and sqlite-vec (`vec0`, exact, `synchronous=FULL`); a Chroma variant with `sync_threshold=20, batch_size=10` so HNSW persistence happens every 20 writes; a `crash_rebuild` operation that SIGKILLs the engine while `rebuild`/`optimize`/`compact` is in flight; write batching in the runner (consecutive inserts with distinct ids go in one call, snapshot unchanged) which cut LanceDB from 65 s to 10 s per history; `analysis/recall_breakdown.py`.

**Engine set now:** Qdrant local, Chroma, Chroma small-sync, LanceDB flat, LanceDB IVF_FLAT, Milvus Lite (Strong, Eventually), sqlite-vec. Five distinct code bases, satisfying the "≥ 4 engines" line of the evidence package, though two (Qdrant local, Milvus Lite) are embedded builds rather than the server engines.

**Runs.**

| Campaign | Config | Result |
|---|---|---|
| Restart, all 9 configs | 2k vectors, dim 16, mi 0.6, restart every 200 | 0 violations, recall 1.0 everywhere (`analysis/2026-09-16-restart-2k-all-engines.md`) |
| Crash + crash-during-rebuild, all 9 configs, 2 seeds | 2k vectors, crash every 200, crash-rebuild every 300 | 0 violations, recall 1.0 everywhere (`analysis/2026-09-16-crash-and-crash-rebuild-2k-2seeds.md`) |
| Scale, 6 configs | 50k vectors, dim 32, 3000 ops (1216 queries each), restart every 500 | 0 violations on all six; recall Chroma 0.9852, Chroma small-sync 0.9884, LanceDB IVF_FLAT, Milvus Lite, Qdrant local, sqlite-vec all 1.0 (`analysis/2026-09-16-scale-50k-dim32.md`). Qdrant local took 354 s and warns above 20k points; server mode needed for larger runs |
| Recall breakdown | Chroma 10k, dim 32 | 11 of 582 queries below 1.0, **all unfiltered**, each missing exactly one neighbour (recall 0.900); every filtered query exact |

**Observations.**

1. **Approximation is separable from staleness in practice, not only in the model.** Across ~5k queries on real engines every discrepancy the classifier saw was an approximation miss; none was a version, ghost, filter, or durability finding. The oracle's tolerance-free rules stayed silent while its recall figure moved. That is the behaviour the paper needs to demonstrate, and the fault-injected engines show the rules do fire when contracts break.
2. **Chroma: filtered queries are exact, unfiltered are approximate.** Consistent with a brute-force scan over the filter's allowed ids versus an HNSW traversal. Worth confirming in the source and stating as a documented deviation, since it means filter selectivity *improves* recall in Chroma, the opposite of the usual filtered-ANN story.
3. **Milvus Lite ignores or hides `Eventually`.** No visibility difference between Strong and Eventually; the documented weakening is not observable in the embedded build. Server-mode Milvus is needed to test it.
4. **SIGKILL is not power loss.** Everything the engines handed to the kernel survived. The result rules out application-buffer loss, not missing `fsync`. Logged as a limitation in the semantic model §8.
5. **Crash-during-rebuild timing.** Rebuilds at 2k vectors take milliseconds, so most kills land just after completion. At 50k+ the window is real (LanceDB `optimize` and IVF training take seconds).

**Decision.** Still negative on contract violations. Two of the five Day-1 "next probes" are done (fourth engine, crash-during-rebuild, persistence settings); remaining: 100k+ scale with rebuilds inside the crash window, concurrent writers (Phase B), and server-mode engines. Gate 2 remains Day 60.

## 2026-12-23 — Day 3: literature pass; environment rebuilt

**Environment.** New container; venv rebuilt from `requirements.txt`; all 9 tests pass. Runs from earlier days survive only as the `analysis/*.md` snapshots and this log, which is what the raw/derived split was for.

**Literature (SciSpace; OpenAlex budget exhausted, rerun pending).** `../literature/closest-work.md` now has 25 verified rows in five groups with exact claim differences, and a draft positioning sentence. The five rows the paper must position against first:

1. **Soni et al. 2026** (ICAISET) — the nearest neighbour: open-source VDBs under filtered search, sustained churn, and warm restart, with a filter-aware recall oracle. They measure recall, latency, memory, and restart readiness; they do not tag versions or classify discrepancies, and restart is a performance event rather than a durability contract. Our contribution must be stated as the *classification*, not as "we also test under churn and restart".
2. **CANDOR-Bench 2026** (SIGMOD) — continuous ANNS under open-world streams with concurrent query–update execution; algorithm-level, recall/throughput only. Their concurrent execution mode is the precedent for our Phase B.
3. **Elle 2020** (PVLDB) — version-revealing writes make client histories checkable; exact reads and transactional isolation. Our tie group and approximation class are what make the same idea sound for approximate top-k.
4. **Big-ANN'23 streaming track** — runbook-driven insert/delete with exact checkpoints; recall only.
5. **Yamashita et al. 2025** — deletion evaluation for graph indexes; efficiency and accuracy of deletion methods, not whether deleted ids are ever returned.

**Implication for the paper.** The gap is real but narrower than the audit's wording: "consistency and freshness failures" has been *measured* as recall under churn (Soni, CANDOR). What has not been done is tolerance-free classification of per-item failures with version tags, deletes, filters, and crash durability, plus history minimization. The contribution sentence in the strategy still holds; the related-work section must lead with Soni et al. and CANDOR-Bench rather than SPFresh.

**Also noted.** Manu (PVLDB 2022) defines Milvus's delta consistency model and tunable levels; it is the source for the "advertised" column and the reason server-mode Milvus matters (Lite showed no observable difference between Strong and Eventually).

**Next.** Read Soni et al. and CANDOR-Bench in full (extract their oracle and workload definitions); rerun the OpenAlex queries; then start Phase B concurrent histories, borrowing generation from DT2 and CANDOR's concurrent mode.

## 2026-12-23 — Day 3, second pass: corrections, harness fixes, reruns

**Corrections to earlier entries.**

1. **Most crash and restart results before today did not test durability.** The generator emitted `flush` (every 50 ops) and `rebuild` (every 100) immediately *before* a restart or crash at the same op index. With stops every 200, 300 or 500 ops, every stop had zero unsynced writes. Affected: Day 1 restart runs, all Day 2 runs. Not affected: Day 1 SIGKILL run (every 120 ops; 4 of 5 crashes had unsynced writes), and Chroma and Qdrant local in general, whose `flush` and `rebuild` are no-ops.
2. **How it stayed hidden.** The planted durability fault was left out of the Day 2 campaigns. When `reproduce.py` ran it today it scored zero findings. `reproduce.py` had never been run before, although the checklist said it passed.
3. **Crash mode mislabelled lag.** `CrashableEngine` forced `has_flush=False`, so `faulty-lag` was reported as ghost and stale.
4. **LanceDB IVF_FLAT recall of 1.0 was an exact scan.** With 4 partitions the default search covers all of them (recall 1.0 by default, 0.48 at one probe).
5. **Milvus Lite `compact` rewrites nothing** (same files and bytes after deleting 1,500 of 2,000 rows). Its crash-during-rebuild runs were not crashes during compaction.
6. **Chroma `batch_size=10` was never applied**; `sync_threshold=20` was.
7. **The morning entry's "25 verified rows" is wrong.** There were 24 rows, 22 from abstracts or search excerpts and 2 unchecked. Nothing has been read in full.

**Fixes.** Stops are now emitted before syncs. The child process reports the engine's real `has_flush`. IVF uses sqrt(n) partitions and 4 probes. The campaign table shows stops with unsynced writes and kills that landed during a rebuild. `vdbo/controls.py` makes a campaign exit nonzero if the reference engine is not clean, a planted fault is not reported as exactly its own class, or no stop had unsynced writes. 24 tests, up from 9. Engine versions pinned.

**Reruns (2k vectors, dim 16, 2 seeds, 818 queries per engine).** All five planted faults detected as exactly their own class in both modes.

| Campaign | Stops with unsynced writes | Planted durability fault | 8 real configurations |
|---|---|---|---|
| Restart (`analysis/2026-12-23-restart-2k-with-controls.md`) | 10/10 | 396 findings | 0 violations |
| SIGKILL + crash during rebuild (`analysis/2026-12-23-crash-and-crash-rebuild-2k-with-controls.md`) | 14/16 | 642 findings | 0 violations |

LanceDB IVF_FLAT recall is now 0.88 to 0.89. None of its 1,905 missed neighbours was a write made since the last sync point, so the misses are index approximation.

**Literature.** The OpenAlex rerun found a group the first pass missed: work that tests vector databases for bugs (VDBFuzz, ICSE 2026; an unpublished PVLDB submission with a tool called TestVDB and 81 reported issues; a study of 1,463 bug fixes). TestVDB checks engines against their documentation, which is close to our contract framing. **The novelty claim is open until it is read.** See group A0 in `../literature/closest-work.md`.

**Next.** Read group A0. Replay historical bugs from the 1,463-fix study against the oracle: this tests whether it finds *real* bugs, which five planted faults cannot show, and it feeds Gate 2. Then Phase B.

## 2026-12-23 — Day 3, third pass: first full reads

Read in full: the 1,463-bug study and the 2030 testing roadmap (notes in `../literature/closest-work.md`). Two consequences.

1. **The oracle problem is stated as open** by the roadmap: telling a legitimate bug from an expected approximation in a top-k difference. That is a stronger motivation than "consistency under churn", which benchmarks already measure as recall.
2. **Sequential histories are the wrong place to look for more bugs.** Staleness and filter faults are about 2 % of the study's bugs, concurrency and state-synchronization faults about 10 %. Phase B and server-mode engines should come before more sequential runs.

Still unread and still decisive for novelty: the TestVDB submission and VDBFuzz.

## 2026-12-23 — Day 3, fourth pass: 50k campaigns were nearly blind; fixed and rerun

**What went wrong, in order.**
1. The 50k SIGKILL campaign hit its one-hour limit with no result: the reference engine rewrote its whole store for every record. It now appends to an fsynced log.
2. The rerun finished in 4 min and **failed its controls**: planted ghost, filter and lag faults were not detected. With about 600 mutations in 50k records, uniform queries almost never have a mutated record in their top-k. This also undermines the 50k run of 2026-09-16, whose banner is updated.
3. Half of all queries now aim at a recent mutation (`focus_share`). That exposed a **false alarm in the oracle**: the planted approximate engine, which drops items at random, was classed as lagging. Lag now needs 5 consistent queries on each side of the flush (`LAG_REPEATS`). No real engine had been reported as lagging, so no earlier finding changes.

**Reruns on commit 355fa8f.** All five planted faults detected as exactly their own class in all three campaigns; the reference engine is clean.

| Campaign | Queries per engine | Queries with a mutated record due | Stops with unsynced writes | Real configurations | Violations |
|---|---|---|---|---|---|
| 50k SIGKILL + crash during rebuild, 1 seed (`analysis/2026-12-23-crash-50k-focused.md`) | 414 | 116 (28 %) | 10/11 | 4 | 0 |
| 2k restart, 2 seeds (`analysis/2026-12-23-restart-2k-focused.md`) | 780 | 534 (68 %) | 10/10 | 8 | 0 |
| 2k SIGKILL + crash during rebuild, 2 seeds (`analysis/2026-12-23-crash-2k-focused.md`) | 780 | 534 (68 %) | 14/16 | 8 | 0 |

These replace the uniform-query 2k tables from earlier today, which remain valid because their controls passed.

**Misses are approximation.** `analysis/miss_by_age.py` splits exact neighbours by when they were written. No real engine missed a record written since the last sync point (0 of 75 due at 50k, 0 of 125 in each 2k campaign). LanceDB IVF_FLAT misses 45.9 % of never-mutated neighbours at 50k (recall 0.554, 4 probes over sqrt(n) partitions on unclustered data), against 15.6 % of mutated and synced ones.

**Limits.** One seed at 50k, with only 120 mutated neighbours due across 414 queries, so rare faults could still be missed there. Planted faults are easy faults. SIGKILL is not power loss. Histories are still sequential.

**Lesson.** Report exposure next to every zero. Three times now (syncs before stops, exact-scan IVF, uniform queries) a clean table came from a test that could not fail.

**Next.** Concurrent histories (Phase B), and replaying historical bugs.

## 2026-12-24 — Day 4: concurrent histories, first real violations

**Built.** `vdbo/concurrent.py` runs writer, reader and maintenance threads, logs the start and end of every call, and flags a result only if no valid order of the overlapping writes explains it. `concurrent_campaign.py` runs it. Validation: 21 tests; in 6,000 random small histories compared with exhaustive search, no explainable history was flagged and over 90 % of the impossible ones were caught; all nine planted concurrency faults were detected over three seeds. Eight were caught on every seed; `faulty-nonmonotonic` was missed on one of three, so a zero for non_monotonic_read is weak evidence.

**Found** (tables, reproductions and limits in `analysis/2026-12-24-concurrent.md`).
1. **Chroma 1.5.9**: a filtered query can return a record whose metadata contradicts the filter, or that never existed in that combination.
2. **Milvus Lite 3.2.2**: at level Strong, queries during a flush can lose sight of acknowledged writes. Cause confirmed in the source and reproduced without threads.
3. **LanceDB 0.42.1**: concurrent upserts of an absent id leave duplicate rows. Already reported upstream (lancedb 2463).

sqlite-vec was clean. The same engines had 0 violations in every sequential campaign, so concurrency is what exposes these.

**Corrected on the way.**
- The first Milvus Lite run used three concurrent writers, which its README excludes. `--serial-writes 1` stays inside the README, and the violations remain.
- Hits without any metadata were first counted as ghosts. They are now `torn_record`.

**Gate 2.** Its stop condition (no reproducible semantic anomaly) is not met: two anomalies with no upstream report found so far, and one rediscovery. Nothing has been reported upstream yet.

**Literature.** VDBFuzz detects crashes only and names a correctness oracle for search results as future work. The TestVDB artifact was read in part; its paper is still unseen. New neighbour: recall-bounded staleness (arXiv 2610.15130). CANDOR-Bench is still unread.

**Next.** Report upstream if approved; read the Chroma source for the cause; server-mode engines; replay of historical bugs.

**Later the same day: checking upstream before reporting.**
- The Milvus Lite flush bug was already known to a maintainer and is fixed on main (PR 407, merged today). It is no longer a new finding.
- Rerunning the campaign on main exposed a second bug that the fix does not cover: a filtered search overlapping the re-insert of a deleted id returns the deleted row. Cause confirmed; a one-line reordering removes it.
- So the count is now: two anomalies with no upstream report found (Chroma filter, Milvus Lite re-insert) and two known ones (LanceDB duplicates, Milvus Lite flush).
- Bug report drafts for the two unreported ones are in `findings/reports/`. Not posted.

**Lesson.** Test the development branch, not only the release, before calling a bug new.

## 2026-12-24 — Day 4, second pass: open points closed, first server engines

- **Weak controls** strengthened; all nine planted faults are now caught on every seed. Their side findings were checked and are true effects.
- **Server engines** added: `chroma-server` and `qdrant-server` (1.21.0, built from source; set `QDRANT_BIN`). The server is killed with the adapter process, otherwise crash tests would test nothing.
- **New: Qdrant server, default settings**, returns points that contradict the filter (495 of 3,654 searches) and short results during deletes. Cause read in the source.
- **Chroma**: cause now confirmed in the source; the bug is also on main.
- **Checker corrected.** A result with 9 of 10 items was counted as hundreds of missing items (14,003 in one Qdrant table). It now counts once per query. No clean verdict changes.
- **`reproduce.py`** now includes the concurrent campaign.
- **Literature**: Big-ANN'23 states that real indexes must support concurrent operations and leaves them out; Elle leaves predicates out. Two searches found no work that tests vector databases for concurrency errors.

**For the paper.** Three of the five findings share one cause: a filtered search made of several reads without a common snapshot. That is a stronger claim than a list of bugs.

**Open.** Maintainers' replies to the three drafts in `findings/reports/`; CANDOR-Bench, Soni et al. and the TestVDB paper unread; Milvus server; 100k+ vectors with concurrency; replay of historical bugs.

## 2026-12-25 — CANDOR-Bench read

- **Correction.** The author hosts an open copy. The earlier note "no open copy" was wrong: the session's network rules had blocked that site.
- **It does not take our claim.** It benchmarks index algorithms and *enforces* consistency with locks in its harness, then measures the cost in QPS. It does not check whether a database returns valid results.
- **Useful for the introduction.** §2.4 calls the locking in Milvus and Qdrant "effective in ensuring correctness". Our Qdrant finding shows a case it does not cover: payloads are looked up after the search.
- **Still unread:** Soni et al. (closed access) and the TestVDB paper (not public).
