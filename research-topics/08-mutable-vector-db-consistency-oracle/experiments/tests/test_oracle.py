"""Classifier validation against engines with known, single-contract faults."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vdbo.adapters import REGISTRY  # noqa: E402
from vdbo.adapters.crash import CrashableEngine  # noqa: E402
from vdbo.controls import EXPECTED as CONTROLS, check_controls  # noqa: E402
from vdbo.generator import GenParams, generate  # noqa: E402
from vdbo.model import History, Record  # noqa: E402
from vdbo.oracle import FailureClass  # noqa: E402
from vdbo.reducer import ddmin  # noqa: E402
from vdbo.runner import run_history  # noqa: E402

SMALL = GenParams(n_initial=200, n_ops=300, dim=8, k=5, restart_every=100, rebuild_every=120, flush_every=60)
EXPECTED = {e: FailureClass(c) for e, c in CONTROLS.items()}


def factory(name):
    return lambda path: REGISTRY[name](path=path, dim=SMALL.dim)


def test_generator_is_deterministic():
    a, b = generate(7, SMALL), generate(7, SMALL)
    assert [o.describe() for o in a.ops] == [o.describe() for o in b.ops]
    assert History.from_jsonable(a.to_jsonable()).to_jsonable() == a.to_jsonable()


def test_reference_engine_is_clean():
    res = run_history(factory("reference"), generate(1, SMALL))
    assert res.error is None
    assert res.violation_classes() == set()
    assert res.mean_recall() == 1.0
    assert res.class_counts().get("approximation", 0) == 0


@pytest.mark.parametrize("engine,expected", sorted(EXPECTED.items()))
def test_single_fault_engines_are_classified_precisely(engine, expected):
    res = run_history(factory(engine), generate(3, SMALL))
    assert res.error is None, res.error
    classes = res.violation_classes()
    assert expected in classes, f"{engine}: expected {expected}, got {res.class_counts()}"
    # precision: the injected fault must be the only violation class (approximation may co-occur for lag engines)
    assert classes == {expected}, f"{engine}: spurious classes {classes - {expected}}: {res.class_counts()}"


@pytest.mark.parametrize("seed", range(5, 25))
def test_approximate_engine_only_costs_recall(seed):
    res = run_history(factory("faulty-approx"), generate(seed, SMALL))
    assert res.violation_classes() == set()
    assert res.mean_recall() < 1.0
    assert res.class_counts()["approximation"] > 0


def test_reducer_finds_small_ghost_history():
    hist = generate(11, SMALL)
    minimal, trials = ddmin(factory("faulty-ghost"), hist, FailureClass.GHOST_RESULT, max_trials=300)
    assert len(minimal.ops) < len(hist.ops) // 4
    res = run_history(factory("faulty-ghost"), minimal)
    assert FailureClass.GHOST_RESULT in res.violation_classes()


@pytest.mark.parametrize("stop", ["restart_every", "crash_every"])
@pytest.mark.parametrize("every", [50, 100, 120, 200])
def test_every_stop_has_unsynced_writes(stop, every):
    """Regression: a flush/rebuild sharing the stop's op index used to run first and sync everything."""
    p = GenParams(**{**SMALL.__dict__, "restart_every": 0, "flush_every": 50, "rebuild_every": 100, "n_ops": 400, stop: every})
    unsynced, at_stop = 0, []
    for op in generate(1, p).ops:
        k = op.kind.value
        if k in ("insert", "upsert", "delete"):
            unsynced += 1
        elif k in ("flush", "rebuild"):
            unsynced = 0
        elif k in ("restart", "crash"):
            at_stop.append(unsynced)
            unsynced = 0
    assert at_stop and all(at_stop), at_stop


@pytest.mark.parametrize("engine", ["reference", *sorted(CONTROLS)])
def test_controls_hold_under_sigkill(engine):
    """Regression: crash mode used to disable the flush probe, so lag was reported as ghost and stale."""
    p = GenParams(**{**SMALL.__dict__, "restart_every": 0, "crash_every": 100})
    res = run_history(lambda path: CrashableEngine(engine, path=path, dim=p.dim), generate(3, p))
    assert res.error is None, res.error
    assert sum(1 for n in res.unsynced_at_stop if n) >= 2
    assert check_controls([res.summary()]) == []


def test_check_controls_rejects_a_missed_fault():
    row = run_history(factory("reference"), generate(1, SMALL)).summary()
    assert check_controls([row]) == []
    assert check_controls([{**row, "engine": "faulty-durability"}])
    assert check_controls([{**row, "stops_with_unsynced_writes": 0}])


def _rec(i, v=1):
    return Record(id=i, version=v, vector=np.zeros(4, dtype=np.float32), metadata={"cat": "a", "num": 1})


def test_durability_fault_loses_only_unflushed_writes(tmp_path):
    eng = REGISTRY["faulty-durability"](path=str(tmp_path), dim=4)
    eng.open()
    eng.upsert([_rec(1), _rec(2)])
    eng.flush()
    eng.upsert([_rec(3)])
    eng.delete([1])
    eng.restart()
    assert set(eng.mem) == {1, 2}


def test_reference_log_survives_a_torn_tail(tmp_path):
    eng = REGISTRY["reference"](path=str(tmp_path), dim=4)
    eng.open()
    eng.upsert([_rec(1), _rec(2)])
    eng.delete([1])
    eng.close()
    with open(eng._store(), "ab") as fh:
        fh.write(b"\x80\x05\x95\x10")  # start of a frame that was never completed
    eng.open()
    eng.upsert([_rec(3)])
    eng.restart()
    assert set(eng.mem) == {2, 3}


@pytest.mark.parametrize("engine", ["reference", *sorted(CONTROLS)])
def test_controls_hold_when_mutated_records_are_rare(engine):
    """Regression: with uniform queries only, three of five planted faults were missed at 50k records."""
    p = GenParams(n_initial=10_000, n_ops=300, dim=16, k=10, restart_every=110)
    res = run_history(lambda path: REGISTRY[engine](path=path, dim=p.dim), generate(1, p))
    assert check_controls([res.summary()]) == []
