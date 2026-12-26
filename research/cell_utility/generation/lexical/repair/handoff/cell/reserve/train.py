"""Same P schedules as before, plus a local coverage requirement for the first merge."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from time import perf_counter_ns as wall

from ......data import require
from .... import fit
from ....context.explore import pack
from ...learn import coverage
from ...service import Ordinary, order
from ...train import CACHE, N, stats
from ...sync.prices import summary
from ...sync.stop.client import Client, Rule, RULES, AUDIT
from ...sync.stop.relay import exchange, postrun
from ..train import FirstFrame, check_tables

HERE = Path(__file__).resolve().parent
FIXED = [r for r in RULES if r.label.startswith("P")]
SCHEDULES = FIXED + [Rule("R"+str(r), 41, 3) for r in range(4, 10)]


class Capture(FirstFrame):
    def read(self, size):
        # P41 and R policies can end the local stream in the first message.
        data = super().read(size)
        if self.head is not None:
            self.head &= 127
        return data


class Independent(Client):
    def advance(self, quota, cap):
        if not self.records and self.goal:
            # Until the first merge, each change depends only on this endpoint.
            while len(self.records) < len(self.indices):
                super().advance(1, len(self.indices))
                if coverage(self.live) >= self.goal:
                    break
            self.lengths[:] = [len(self.records)]
        else:
            super().advance(quota, cap)


def endpoint(repo, side):
    service = Ordinary(repo)
    for r in range(N):
        local = order(r).reshape(2, 41)[side]
        for rule in SCHEDULES:
            client = Independent(service, local, sys.stdin.buffer, sys.stdout.buffer)
            client.goal = target(rule.label)
            client.run(rule)
            client.audit()
            sys.stdout.buffer.write(bytes([client.lengths[0]]))
            sys.stdout.buffer.flush()
    sys.stdout.buffer.write(CACHE.pack(*service.cache()))
    sys.stdout.buffer.flush()


def target(key):
    return 2**(int(key[1:])-1) if key.startswith("R") else 0


@contextmanager
def workers(repo):
    pair = []
    try:
        for side in range(2):
            p = subprocess.Popen([sys.executable, "-B", "-m",
                                  "generation.lexical.repair.handoff.cell.reserve.train",
                                  "endpoint", str(repo), str(side)],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            pair.append(p)
            p.stdout = Capture(p.stdout)
        yield pair
    finally:
        for p in pair:
            p.stdin.close()
        codes = [p.wait() for p in pair]
        for p in pair:
            p.stdout.pipe.close()
        require(codes == [0, 0], "local services")


def collect(repo):
    models, rows = {}, {}
    digest = hashlib.sha256()
    with workers(repo) as pair:
        for r in range(N):
            for rule in SCHEDULES:
                for p in pair:
                    p.stdout.reset()
                row, _, final, proofs = exchange(pair, rule.stop)
                postrun(pair, row, proofs)
                lengths = [struct.unpack("B", p.stdout.read(1))[0] for p in pair]
                masks = (pair[0].stdout.first, pair[1].stdout.first, final)
                for value in masks:
                    digest.update(pack(value))
                key = rule.label
                for side in range(2):
                    row[f"prefix_{side}"] = lengths[side]
                    row[f"coverage_{side}"] = coverage(masks[side])
                    if key.startswith("P"):
                        require(lengths[side] == rule.cap, "fixed prefix")
                    else:
                        require(row[f"coverage_{side}"] >= target(key) or lengths[side] == 41,
                                "independent threshold or exhaustion")
                row["misses"] = sum(row[f"coverage_{i}"] < target(key) for i in range(2))
                models[r, key] = masks
                rows.setdefault(key, []).append(row)
        cache = [stats(CACHE.unpack(p.stdout.read(CACHE.size))) for p in pair]
    old = json.loads((HERE.parent.parent/"sync"/"stop"/"lock.json").read_text())
    measured = {k: summary(group) for k, group in rows.items()}
    for rule in FIXED:
        k = rule.label
        require(all(measured[k][f] == v for f, v in old["runs"][k].items()), "fixed replay")
    require(cache == old["cache"], "same independent cache")
    total = sum(row["bytes"] for group in rows.values() for row in group)
    return dict(snapshot_digest=digest.hexdigest(), runs=measured, cache=cache,
                model_bytes=total, audit_bytes=2*(CACHE.size+len(models)*(AUDIT.size+1))), models


def prepare(repo, binary):
    start = wall()
    report, models = collect(repo)
    mid = wall()
    truth = {s.label: check_tables(binary, [models[r, s.label] for r in range(N)]) for s in SCHEDULES}
    for k, check in truth.items():
        for i, label in enumerate(("A", "B")):
            require(check["accepted"][label] == report["runs"][k][f"coverage_{i}"], "native coverage")
    old = json.loads((HERE.parent/"lock.json").read_text())
    require(old["reader_source"] == hashlib.sha256((HERE.parent/"reader.rs").read_bytes()).hexdigest()
            and truth["P3"] == old["truth_tables"], "P3 native replay")
    report["truth"] = truth
    return report, dict(training_ns=mid-start, exhaustive_ns=wall()-mid), models


if __name__ == "__main__":
    if sys.argv[1] == "endpoint":
        endpoint(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        result, timing, _ = prepare(Path(sys.argv[1]), Path(sys.argv[2]))
        print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
        fit.emit(result)
