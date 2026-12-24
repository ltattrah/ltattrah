"""Concurrent campaign: several client threads per engine, checked with vdbo/concurrent.py.

    python concurrent_campaign.py --engines controls chroma lancedb lancedb-ivfflat milvus-lite sqlite-vec --seeds 1 2 3

``controls`` stands for all planted faults plus the two engines that must come out clean. The exit status
is nonzero if a control misbehaves. Qdrant's local mode is refused: its documentation sends concurrent
users to the server.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import platform
import subprocess
import sys
import time
import traceback
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

from vdbo.adapters import make
from vdbo.adapters.faulty_concurrent import CONCURRENT_CONTROLS, CONCURRENT_EXPECTED
from vdbo.concurrent import CLASSES, ConcParams, check, run_concurrent

HERE = Path(__file__).resolve().parent
EXPOSURE = ("writes", "reads", "reads_overlapping_a_write", "reads_with_contested_hit", "reads_with_order_constraint")


def run_one(task: tuple) -> dict:
    engine, seed, params = task
    sys.setswitchinterval(5e-4)  # switch threads often, so that more interleavings occur
    p = ConcParams(**params)
    build = CONCURRENT_CONTROLS.get(engine) or (lambda **kw: make(engine, **kw))
    t = time.time()
    row = {"engine": engine, "seed": seed, "version": "", "counts": dict.fromkeys(CLASSES, 0), "exposure": {}, "errors": [], "failed": None, "violations": []}
    try:
        tr = run_concurrent(lambda path: build(path=path, dim=p.dim), seed, p)
        rep = check(tr)
        row.update(version=tr.engine_version, counts=rep.counts(), exposure=rep.exposure, errors=tr.errors, exact=tr.exact)
        for v in rep.violations[:200]:
            r = None if v.read is None else tr.reads[v.read]
            row["violations"].append({"class": v.cls, "id": v.id, "detail": v.detail,
                                      "read": r and {"inv": r.inv, "resp": r.resp, "thread": r.thread, "filter": r.filter.describe(), "hits": [[h.id, h.version] for h in r.hits]},
                                      "writes_to_id": [[w.version, w.inv, w.resp if w.resp < 1e300 else None, w.thread] for w in tr.writes if w.id == v.id]})
    except Exception:  # noqa: BLE001 - an engine that breaks is a result, not a reason to lose the campaign
        row["failed"] = traceback.format_exc()[-1500:]
    row["seconds"] = round(time.time() - t, 1)
    return row


def control_problems(rows: list[dict]) -> list[str]:
    out = []
    by = defaultdict(Counter)
    for r in rows:
        if r["engine"] in CONCURRENT_EXPECTED:
            by[r["engine"]].update(r["counts"])
            if r["failed"] or r["errors"]:
                out.append(f"control {r['engine']} seed {r['seed']}: errors")
    for eng, c in by.items():
        want = CONCURRENT_EXPECTED[eng]
        got = sorted(k for k, n in c.items() if n)
        if (want is None and got) or (want is not None and want not in got):
            out.append(f"control {eng}: expected {want or 'nothing'}, got {got}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engines", nargs="+", required=True)
    ap.add_argument("--seeds", nargs="+", type=int, default=[1])
    ap.add_argument("--jobs", type=int, default=1, help="engines at once; each already uses several threads")
    for name, default in asdict(ConcParams()).items():
        ap.add_argument("--" + name.replace("_", "-"), type=type(default), default=default)
    a = ap.parse_args(argv)
    engines = [e for x in a.engines for e in (CONCURRENT_CONTROLS if x == "controls" else [x])]
    if any(e.startswith("qdrant-local") for e in engines):
        ap.error("qdrant-local does not support concurrent clients")
    params = {k: getattr(a, k) for k in asdict(ConcParams())}
    out = HERE / "runs" / (time.strftime("%Y%m%dT%H%M%S", time.gmtime()) + f"-concurrent-{os.getpid()}")
    out.mkdir(parents=True)
    git = lambda *c: subprocess.run(["git", *c], cwd=HERE, capture_output=True, text=True).stdout.strip()  # noqa: E731
    (out / "run.json").write_text(json.dumps({"params": params, "engines": engines, "seeds": a.seeds, "git_commit": git("rev-parse", "HEAD"), "git_dirty": bool(git("status", "--porcelain", ".")), "python": sys.version, "platform": platform.platform()}, indent=1))
    tasks = [(e, s, params) for e in engines for s in a.seeds]
    with ProcessPoolExecutor(a.jobs, mp_context=mp.get_context("spawn")) as ex:
        rows = []
        for r in ex.map(run_one, tasks):
            rows.append(r)
            print(f"{r['engine']:22s} seed={r['seed']} { {k: n for k, n in r['counts'].items() if n} } errors={len(r['errors'])} {'FAILED' if r['failed'] else ''} {r['seconds']}s", flush=True)
    (out / "results.jsonl").write_text("".join(json.dumps(r, default=str) + "\n" for r in rows))
    lines = ["| engine | version | " + " | ".join(x.replace("_", " ") for x in EXPOSURE) + " | call errors | " + " | ".join(c.replace("_", " ") for c in CLASSES) + " |",
             "|" + "---|" * (3 + len(EXPOSURE) + len(CLASSES))]
    for e in engines:
        rs = [r for r in rows if r["engine"] == e]
        lines.append(f"| {e} | {rs[0]['version']} | " + " | ".join(str(sum(r["exposure"].get(x, 0) for r in rs)) for x in EXPOSURE)
                     + f" | {sum(len(r['errors']) for r in rs)}{' (run failed)' if any(r['failed'] for r in rs) else ''} | " + " | ".join(str(sum(r["counts"][c] for r in rs)) for c in CLASSES) + " |")
    (out / "table.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    problems = control_problems(rows)
    for x in problems:
        print("CONTROL FAILED:", x)
    print("wrote", out)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
