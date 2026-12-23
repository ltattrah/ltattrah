# Closest-work matrix

Topic 02: Safety-Constrained Online Controller Selection for Intermittent and Asymmetric Access Networks

Fill every row until at least five neighboring papers have an **exact** statement of how this paper's claim differs. Seeded from the audit and from general background knowledge; rows without a reference number have not been checked against any source. Add the papers found in `search-log.csv`. Reference numbers link to `../../REFERENCES.md`.

| Work | Venue / year | What it claims | Method and data | Limitation it states | Exact claim difference from this paper | Status |
|---|---|---|---|---|---|---|
| Mutant [[11]](https://cs.slu.edu/~esposito/Esposito_NSDI_2025.pdf) | | Online RL that learns from existing protocols | | | No explicit safety constraint; compared as a baseline when the artifact is available | seeded |
| Aurora [[12]](https://proceedings.mlr.press/v97/jay19a.html) | | Deep RL congestion control | | | Learned actions, offline training; here the action set is existing controllers and safety is enforced online | seeded |
| Conservative bandits (Wu et al.), safe exploration literature  | | Regret with performance constraints | | | Applied to a networking regime with delay, loss, and fairness constraints; needs a networking insight | seeded |
| Rule-based controller switchers  | | Heuristic switching | | | Baseline; the paper must show the learner is not merely a tuned heuristic | seeded |
| Satellite / cellular CC studies  | | Regime-specific controllers | | | Regime definitions reused; contribution is the safe selector across regimes | seeded |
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
