"""Standalone reproduction, using only lancedb and the standard library.

merge_insert("id").when_matched_update_all().when_not_matched_insert_all() is LanceDB's documented upsert.
Ids are unique at the start, so they should stay unique.

    python lancedb_duplicate_rows.py contend [seconds]    two threads upsert the same absent id at the same time
    python lancedb_duplicate_rows.py compact [seconds]    one thread upserts existing ids, another builds an index and optimizes
    python lancedb_duplicate_rows.py serial  [seconds]    control: the same calls, one after another
"""
import random
import sys
import tempfile
import threading
import time
from collections import Counter

import lancedb

mode, seconds = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10
db = lancedb.connect(tempfile.mkdtemp(prefix="lance-repro-"))
rnd = random.Random(0)
row = lambda i, n: {"id": i, "vector": [rnd.random() for _ in range(8)], "n": n}  # noqa: E731
t = db.create_table("t", [row(i, 0) for i in range(1000)])
upsert = lambda rows: t.merge_insert("id").when_matched_update_all().when_not_matched_insert_all().execute(rows)  # noqa: E731
errors = Counter()


def maintain():
    try:
        t.create_index(metric="l2", index_type="IVF_FLAT", num_partitions=8, replace=True)
        t.optimize()
    except Exception as e:  # noqa: BLE001 - commit conflicts are documented and retryable
        errors[str(e)[:60]] += 1


def report(calls):
    ids = Counter(t.to_arrow().column("id").to_pylist())
    dup = {i: c for i, c in ids.items() if c > 1}
    example = t.search().where(f"id = {next(iter(dup))}").select(["id", "n"]).to_list() if dup else None
    print(f"lancedb {lancedb.__version__} {mode}: {calls} upserts, {len(dup)} ids stored more than once, example {example}, maintenance errors {sum(errors.values())}")


end, calls = time.time() + seconds, 0
if mode == "contend":
    while time.time() < end:
        new = 10_000 + calls
        gate = threading.Barrier(2)

        def one(n):
            gate.wait()
            upsert([row(new, n)])

        ths = [threading.Thread(target=one, args=(n,)) for n in (1, 2)]
        [x.start() for x in ths]
        [x.join() for x in ths]
        calls += 2
else:
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            maintain()

    th = threading.Thread(target=loop)
    if mode == "compact":
        th.start()
    while time.time() < end:
        upsert([row(rnd.randrange(1000), calls)])
        calls += 1
        if mode == "serial" and calls % 10 == 0:
            maintain()
    stop.set()
    if mode == "compact":
        th.join()
report(calls)
