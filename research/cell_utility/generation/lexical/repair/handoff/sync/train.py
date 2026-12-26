"""Recreate normal service at two independent local workers and meter both directions."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

from .....data import require
from ... import fit
from ..train import N, CACHE, PERIODS, stats
from .prices import summary, comparisons, prices
from .relay import exchange, postrun
from .stream import CONFIGS, AUDIT, endpoint

HERE = Path(__file__).resolve().parent


@contextmanager
def workers(repo):
    pair = []
    try:
        for side in range(2):
            pair.append(subprocess.Popen(
                [sys.executable, "-B", "-m", "generation.lexical.repair.handoff.sync.train",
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
            for family, limit in CONFIGS:
                for mode in ("F", "D"):
                    name = family + str(limit) + mode
                    row, versions, merged = exchange(pair, mode)
                    postrun(pair, row)
                    comparable = {k: v for k, v in row.items()
                                  if k not in ("up_bytes", "down_bytes", "bytes", "empty", "payload")}
                    if mode == "F":
                        reference = (comparable, versions)
                    else:
                        require(reference == (comparable, versions), "same complete version sequence")
                    for version in versions:
                        digest.update(version)
                    models[r, name] = merged
                    runs.setdefault(name, []).append(row)
        cache = [stats(CACHE.unpack(p.stdout.read(CACHE.size))) for p in pair]
        require(all(not p.stdout.read(1) for p in pair), "no uncounted messages")
    times = {"dual_wall_ns": wall()-start}
    result = {k: summary(rows) for k, rows in runs.items()}
    old = json.loads((HERE.parent/"lock.json").read_text())
    for b in PERIODS:
        prev = old["runs"][str(b)]
        for mode in ("F", "D"):
            now = result["P"+str(b)+mode]
            for field in ("teacher", "student", "teacher_writes", "student_writes",
                          "passed", "independent", "drift"):
                require(now[field] == prev[field], "fixed frequency reproduces previous study")
            if mode == "F":
                require(now["payload"]["mean"] == prev["bytes_per_two_way_run"], "payload")
    n = len(models)
    wire = {k: sum(row[k] for rows in runs.values() for row in rows)
            for k in ("bytes", "headers", "payload", "up_bytes", "down_bytes", "empty")}
    wire.update(runs=n, counter_bytes=2*n*AUDIT.size+2*CACHE.size,
                counter_bytes_per_run=2*AUDIT.size)
    return dict(runs=result, paired_E1D_minus=comparisons(runs), nondominated=prices(runs),
                total=wire, cache=cache, version_digest=digest.hexdigest()), times, models


if __name__ == "__main__":
    if sys.argv[1] == "endpoint":
        require(len(sys.argv) == 4 and sys.argv[3] in ("0", "1") and not sys.stdin.isatty()
                and not sys.stdout.isatty(), "internal endpoint")
        endpoint(Path(sys.argv[2]), int(sys.argv[3]), sys.stdin.buffer, sys.stdout.buffer)
    else:
        report, timing, _ = prepare(Path(sys.argv[1]))
        print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
        fit.emit(report)
