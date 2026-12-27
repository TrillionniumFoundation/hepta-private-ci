"""Evaluate the unmodified V4 cost auditor on every original prefix. No scientific inputs."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tarfile
import time

SOURCE = "842152b89dc9393cd3bb448c99d04cea7f9f5c2948981e219c0ca852de1d2cb6"
COST = "8392a0241d19d6b36bf0e891e95445fff9d3d7d6f1e119ae8c9e442b51ddffe3"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def extract(src, dest):
    check(sha256(src.read_bytes()).hexdigest() == SOURCE, "wrong frozen source")
    dest.mkdir()
    with tarfile.open(src, "r:gz") as archive:
        for path in archive:
            if path.name.endswith(".py") and path.isfile():
                archive.extract(path, dest, filter="data")


def load_costs(path):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == COST, "wrong original costs")
    rows = json.loads(raw)
    check(len(rows) == 8052, "cost universe")
    return rows


def init(pristine, costs):
    global rows, oracle
    sys.path.insert(0, str(pristine / "references" / "cost"))
    import cost_ledger
    oracle = cost_ledger
    rows = load_costs(costs)


def block(group):
    out = []
    for n in group:
        sub = rows[:n]
        start = time.process_time_ns()
        report = oracle.audit(sub)
        cpu = time.process_time_ns() - start
        focus = sub[-1]["unit"] if sub else None
        out.append([n, digest(report["units"][focus] if focus else report["units"]),
                    digest(report) if not n % 128 or n == len(rows) else None, cpu])
    return out


def generate(src, costs, root, workers):
    root.mkdir()
    pristine = root / "original"
    extract(src, pristine)
    steps = len(load_costs(costs)) + 1
    start = time.monotonic_ns()
    results = []
    # Interleave expensive late and cheap early prefixes across workers.
    groups = [range(i, steps, 256) for i in range(256)]
    with ProcessPoolExecutor(max_workers=workers, initializer=init, initargs=(pristine, costs)) as pool:
        for i, data in enumerate(pool.map(block, groups)):
            results.extend(data)
            if i % 16 == 15:
                print(len(results), "audits", (time.monotonic_ns()-start)/1e9, flush=True)
    results.sort()
    check([r[0] for r in results] == list(range(steps)), "missing prefix")
    elapsed = time.monotonic_ns()-start
    (root / "reference.json").write_text(json.dumps(
        dict(source=SOURCE, costs=COST, workers=workers, wall_ns=elapsed, rows=results)))
    print(len(results), digest([r[:3] for r in results]), elapsed)


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
