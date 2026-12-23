"""How often was a mutated record due in the exact top-k, and how often did each engine miss it?

    python analysis/miss_by_age.py runs/<stamp>-<hash>

Regenerates the histories from ``run.json`` and splits every exact top-k neighbour into three groups:
``initial`` (never mutated), ``synced`` (written after loading, before the last sync point) and ``fresh``
(written since the last sync point). The ``due`` line is the exposure: a campaign in which few mutated
records are due cannot say anything about contracts, whatever its violation count.

``fresh`` is an upper bound for engines with a real flush, because probe flushes issued during the
campaign are extra sync points that this replay does not see.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vdbo.generator import GenParams, generate  # noqa: E402
from vdbo.model import OpKind  # noqa: E402
from vdbo.snapshot import Snapshot  # noqa: E402

GROUPS = ("initial", "synced", "fresh")


def main(run_dir: str) -> None:
    run = Path(run_dir)
    c = json.loads((run / "run.json").read_text())["config"]
    missed = defaultdict(set)
    for line in (run / "approximation.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["class"] == "approximation" and "outside" not in r["detail"]:
            missed[(r["seed"], r["mutation_intensity"], r["op_index"], r["id"])].add(r["engine"])
    due, miss, q_with_mutated, n_q = Counter(), defaultdict(Counter), 0, 0
    for seed in c["seeds"]:
        for mi in c["intensities"]:
            p = GenParams(n_initial=c["n_initial"], n_ops=c["n_ops"], dim=c["dim"], k=c["k"], mutation_intensity=mi,
                          restart_every=0 if c["crash"] else c["restart_every"], crash_every=c["crash_every"] if c["crash"] else 0,
                          crash_rebuild_every=c["crash_rebuild_every"] if c["crash_rebuild"] else 0)
            snap = Snapshot()
            for i, op in enumerate(generate(seed, p).ops):
                if op.kind != OpKind.QUERY:
                    snap.apply(op, i)
                    continue
                n_q += 1
                groups = set()
                for rid, _ in snap.exact_topk(op.query, op.k, op.filter)[0][: op.k]:
                    w = snap.writes[rid]
                    g = "initial" if w.op_index < p.n_initial else ("synced" if w.synced else "fresh")
                    groups.add(g)
                    due[g] += 1
                    for eng in missed.get((seed, mi, i, rid), ()):
                        miss[eng][g] += 1
                q_with_mutated += bool(groups - {"initial"})
    print(f"queries {n_q}, with a mutated record due {q_with_mutated} ({q_with_mutated / n_q:.0%})")
    print(f"{'due':22s} " + "  ".join(f"{g} {due[g]}" for g in GROUPS))
    for eng in sorted(miss):
        print(f"{eng:22s} " + "  ".join(f"{g} {miss[eng][g]} ({miss[eng][g] / max(due[g], 1):.1%})" for g in GROUPS))


if __name__ == "__main__":
    main(sys.argv[1])
