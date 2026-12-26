"""Thirty schedules on each of the same 32 disjoint two-endpoint allocations."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

from ......data import require
from .... import fit
from ...train import N, CACHE, stats
from ..prices import summary
from .prices import report
from .relay import exchange, postrun
from .client import RULES, AUDIT, endpoint

HERE = Path(__file__).resolve().parent


@contextmanager
def workers(repo):
    pair = []
    try:
        for side in range(2):
            pair.append(subprocess.Popen(
                [sys.executable, "-B", "-m", "generation.lexical.repair.handoff.sync.stop.train",
                 "endpoint", str(repo), str(side)], stdin=subprocess.PIPE, stdout=subprocess.PIPE))
        yield pair
    finally:
        for p in pair:
            p.stdin.close()
        codes = [p.wait() for p in pair]
        for p in pair:
            p.stdout.close()
        require(codes == [0, 0], "two local endpoints")


def prepare(repo):
    start = wall()
    models, runs = {}, {}
    digest = hashlib.sha256()
    with workers(repo) as pair:
        for r in range(N):
            old = None
            for rule in RULES:
                row, versions, merged, proofs = exchange(pair, rule.stop)
                postrun(pair, row, proofs)
                if not rule.stop:
                    old = versions
                elif old is not None:
                    require(old[:len(versions)] == versions and all(v == versions[-1]
                            for v in old[len(versions):]), "only unchanged versions omitted")
                    old = None
                for version in versions:
                    digest.update(version)
                models[r, rule.label] = merged
                runs.setdefault(rule.label, []).append(row)
        cache = [stats(CACHE.unpack(p.stdout.read(CACHE.size))) for p in pair]
        require(all(not p.stdout.read(1) for p in pair), "no other traffic")
    times = {"dual_wall_ns": wall()-start}
    result = {k: summary(rows) for k, rows in runs.items()}
    previous = json.loads((HERE.parent/"lock.json").read_text())
    for k, fields in previous["runs"].items():
        if k.endswith("D"):
            rerun = result["old"+k[:-1]]
            require(all(rerun[s] == value for s, value in fields.items()), "old schedule reproduced")
    n = len(models)
    wire = {k: sum(row[k] for rows in runs.values() for row in rows)
            for k in ("bytes", "headers", "payload", "up_bytes", "down_bytes", "empty")}
    wire.update(runs=n, counter_bytes=2*n*AUDIT.size+2*CACHE.size,
                counter_bytes_per_run=2*AUDIT.size)
    return dict(runs=result, comparisons=report(runs), total=wire, cache=cache,
                version_digest=digest.hexdigest()), times, models


if __name__ == "__main__":
    if sys.argv[1] == "endpoint":
        require(len(sys.argv) == 4 and sys.argv[3] in ("0", "1") and not sys.stdin.isatty()
                and not sys.stdout.isatty(), "internal endpoint")
        endpoint(Path(sys.argv[2]), int(sys.argv[3]), sys.stdin.buffer, sys.stdout.buffer)
    else:
        result, timing, _ = prepare(Path(sys.argv[1]))
        print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
        fit.emit(result)
