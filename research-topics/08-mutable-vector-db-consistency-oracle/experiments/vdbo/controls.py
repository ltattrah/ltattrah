"""Positive and negative controls. A clean result for a real engine means nothing unless, in the same
campaign, the reference engine stays clean and every planted fault is reported as exactly its own class."""
from __future__ import annotations

EXPECTED = {
    "faulty-ghost": "ghost_result",
    "faulty-stale": "stale_version",
    "faulty-lag": "visibility_lag",
    "faulty-filter": "filter_inconsistency",
    "faulty-durability": "durability_loss",
}
CLASSES = tuple(EXPECTED.values())


def check_controls(rows: list[dict]) -> list[str]:
    """``rows`` are ``RunResult.summary()`` dicts. Returns the problems found, empty if the campaign is sound."""
    problems: list[str] = []
    by_engine: dict[str, list[dict]] = {}
    for r in rows:
        by_engine.setdefault(r["engine"].removesuffix("+crash"), []).append(r)
        if r["error"]:
            problems.append(f"{r['engine']}: run error {r['error']}")
        if r["stops"] and not r["stops_with_unsynced_writes"]:
            problems.append(f"{r['engine']}: no restart/crash had unsynced writes, durability was not tested")
    for engine, rs in by_engine.items():
        if engine not in EXPECTED and engine != "reference":
            continue
        got = {c for c in CLASSES if any(r[c] for r in rs)}
        want = {EXPECTED[engine]} if engine in EXPECTED else set()
        if got != want:
            problems.append(f"control {engine}: expected {sorted(want)}, got {sorted(got)}")
    return problems
