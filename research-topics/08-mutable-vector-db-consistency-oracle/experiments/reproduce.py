"""One-command reproduction entry point for Topic 08.

    python reproduce.py --small     # oracle self-validation + a short campaign on every locally available engine
    python reproduce.py             # full pilot: three mutation intensities, three seeds, clean restarts and SIGKILL crashes

Runs write to ``runs/<timestamp>-<confighash>/`` with provenance (see ``../../common/provenance.py``).
Exits nonzero if any control fails: the reference engine must stay clean and each planted fault must be
reported as exactly its own class.

Requires the packages in ``requirements.txt`` (a virtualenv is recommended; see ``README.md``).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import campaign  # noqa: E402
import concurrent_campaign  # noqa: E402
from vdbo.adapters import available_real_engines  # noqa: E402


def concurrent(real: list[str], seeds: list[str], writes: str) -> int:
    """Concurrent clients. Violations in real engines are findings, not failures; only controls can fail."""
    common = ["--seeds", *seeds, "--writes-per-writer", writes]
    engines = [e for e in real if not e.startswith("qdrant-local")]  # its documentation excludes concurrent use
    serial = [e for e in engines if e.startswith("milvus-lite")]  # its README asks for serialized writes
    rc = concurrent_campaign.main(["--engines", "controls", *[e for e in engines if e not in serial], *common])
    if serial:
        rc |= concurrent_campaign.main(["--engines", *serial, *common, "--serial-writes", "1"])
    return rc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--small", action="store_true")
    ap.add_argument("--skip-tests", action="store_true")
    args = ap.parse_args()

    if not args.skip_tests:
        print("== oracle self-validation (reference + single-fault engines) ==", flush=True)
        rc = subprocess.call([sys.executable, "-m", "pytest", str(HERE / "tests"), "-q"])
        if rc != 0:
            print("self-validation failed; not running engines", file=sys.stderr)
            return rc

    real = sorted(available_real_engines())
    engines = ["reference", "faulty-ghost", "faulty-stale", "faulty-lag", "faulty-filter", "faulty-durability", *real]
    print(f"== engines: {engines} ==", flush=True)
    jobs = str(min(4, os.cpu_count() or 1))
    if args.small:
        common = ["--engines", *engines, "--n-initial", "300", "--n-ops", "300", "--dim", "8", "--k", "5", "--seeds", "1", "--jobs", jobs]
        rc = campaign.main([*common, "--intensities", "0.6", "--restart-every", "100", "--reduce"])
        rc |= campaign.main([*common, "--intensities", "0.6", "--crash", "--crash-every", "100"])
        return rc | concurrent(real, seeds=["1"], writes="100")
    common = ["--engines", *engines, "--n-initial", "5000", "--n-ops", "3000", "--dim", "32", "--k", "10", "--seeds", "1", "2", "3", "--intensities", "0.3", "0.6", "0.9", "--jobs", jobs]
    rc = campaign.main([*common, "--reduce"])
    rc |= campaign.main([*common, "--crash", "--crash-every", "250"])
    return rc | concurrent(real, seeds=["1", "2", "3"], writes="200")


if __name__ == "__main__":
    raise SystemExit(main())
