# Closest-work matrix

Topic 12: Capability-Safe Retrieval-Augmented Generation with Provenance-Enforced Control Flow Under Adaptive Indirect Prompt Injection

Fill every row until at least five neighboring papers have an **exact** statement of how this paper's claim differs. Seeded from the audit and from general background knowledge; rows without a reference number have not been checked against any source. Add the papers found in `search-log.csv`. Reference numbers link to `../../REFERENCES.md`.

| Work | Venue / year | What it claims | Method and data | Limitation it states | Exact claim difference from this paper | Status |
|---|---|---|---|---|---|---|
| Zhan et al. [[32]](https://aclanthology.org/2025.findings-naacl.395/) | | Adaptive attacks break IPI defenses | | | Attack methodology reused; defense here is external and evaluated adaptively | seeded |
| Chang et al. [[33]](https://www.usenix.org/conference/usenixsecurity26/presentation/chang-hongyan) | | IPI in the wild for LLM systems | | | Threat realism; informs task and attack design | seeded |
| StruQ [[34]](https://www.usenix.org/system/files/usenixsecurity25-chen-sizhe.pdf) | | Structured queries separating data and instruction | | | Baseline; StruQ hardens the model, this design enforces outside it | seeded |
| Information-flow control for LLM agents (taint tracking proposals)  | | Label propagation | | | Implemented end-to-end with tools, provenance on arguments, and adaptive evaluation on local models | seeded |
| Tool-permission frameworks  | | Coarse allow/deny | | | Provenance-conditioned, per-argument capability policy | seeded |
| | | | | | | to find |
| | | | | | | to find |
| | | | | | | to find |

## Claim–method–data–limitation notes

One subsection per paper read in full (target 25–40 by Day 14).

### <Author year> — <short title>
- **Claim:**
- **Method:**
- **Data / systems:**
- **Stated limitations:**
- **Relevance to RQs:**
- **Reusable artifact?**
