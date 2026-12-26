"""Intercept only the initial two model frames and the common result of locked P3."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

import numpy as np

from .....data import require
from ... import fit
from ...context.explore import pack
from ...context.score import first_candidate
from ...factors.training import summarize
from ..learn import initial
from ..service import Ordinary, order
from ..train import CACHE, N, stats
from ..sync.codec import decode
from ..sync.prices import summary
from ..sync.stop.client import Client, RULES, AUDIT
from ..sync.stop.relay import exchange, postrun
from .bridge import reader, bill

HERE = Path(__file__).resolve().parent
[P3] = [rule for rule in RULES if rule.label == "P3"]


class FirstFrame:
    """Tee the first framed uplink only. No observation or task data traverse this pipe."""
    def __init__(self, pipe):
        self.pipe = pipe
        self.reset()

    def reset(self):
        self.head = None
        self.first = None

    def read(self, size):
        data = self.pipe.read(size)
        if self.head is None:
            require(len(data) == 1, "header")
            self.head = data[0]
        elif self.first is None:
            require(self.head == len(data), "initial frame, not terminal")
            self.first = decode("D", initial(), data)
        return data


def endpoint(repo, side):
    service = Ordinary(repo)
    for r in range(N):
        local = order(r).reshape(2, 41)[side]
        client = Client(service, local, sys.stdin.buffer, sys.stdout.buffer)
        client.run(P3)
        client.audit()
    sys.stdout.buffer.write(CACHE.pack(*service.cache()))
    sys.stdout.buffer.flush()


@contextmanager
def workers(repo):
    pair = []
    try:
        for side in range(2):
            p = subprocess.Popen([sys.executable, "-B", "-m", "generation.lexical.repair.handoff.cell.train",
                                  "endpoint", str(repo), str(side)],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            pair.append(p)
            p.stdout = FirstFrame(p.stdout)
        yield pair
    finally:
        for p in pair:
            p.stdin.close()
        codes = [p.wait() for p in pair]
        for p in pair:
            p.stdout.pipe.close()
        require(codes == [0, 0], "normal service processes")


def collect(repo):
    models, rows = [], []
    digest = hashlib.sha256()
    with workers(repo) as pair:
        for _ in range(N):
            for p in pair:
                p.stdout.reset()
            row, _, final, proofs = exchange(pair, P3.stop)
            postrun(pair, row, proofs)
            snapshots = (pair[0].stdout.first, pair[1].stdout.first, final)
            for value in snapshots:
                digest.update(pack(value))
            models.append(snapshots)
            rows.append(row)
        cache = [stats(CACHE.unpack(p.stdout.read(CACHE.size))) for p in pair]
    old = json.loads((HERE.parent/"sync"/"stop"/"lock.json").read_text())
    measured = summary(rows)
    require(measured == old["runs"]["P3"] and cache == old["cache"], "all P3 costs and outcomes")
    return dict(snapshot_digest=digest.hexdigest(), runs=N, before_transfer=measured, cache=cache,
                model_bytes=sum(r["bytes"] for r in rows), audit_bytes=2*(CACHE.size+N*AUDIT.size)), models


def check_tables(binary, models):
    ledger = []
    approved = {"A": [], "B": [], "joint": []}
    answers = np.arange(256)[:, None]
    d = fit.dictionary((answers & (1 << np.arange(8))) != 0)
    for a, b, joint in models:
        for left, right, label, sole in ((a, b, "A", a), (a, b, "B", b)):
            with reader(binary, ledger) as host:
                host.allow_mock_mms((left, right, joint))
                if label == "A":
                    code, actual = host.serve(range(256), tuple)
                    require(code == "committed" and np.array_equal(actual, first_candidate(d, joint)),
                            "all combined decisions")
                    approved["joint"].append(sum(x >= 0 for x in actual))
                host.withdraw("B" if label == "A" else "A")
                code, actual = host.serve(range(256), tuple)
                require(code == "committed" and np.array_equal(actual, first_candidate(d, sole)),
                        "all single-source decisions")
                approved[label].append(sum(x >= 0 for x in actual))
    return dict(transport=bill(ledger), checks=3*N*256,
                accepted={k: summarize(rows) for k, rows in approved.items()})


def prepare(repo, binary):
    start = wall()
    report, models = collect(repo)
    mid = wall()
    report["truth_tables"] = check_tables(binary, models)
    report["reader_source"] = hashlib.sha256((HERE/"reader.rs").read_bytes()).hexdigest()
    return report, dict(training_ns=mid-start, exhaustive_ns=wall()-mid), models


if __name__ == "__main__":
    if sys.argv[1] == "endpoint":
        endpoint(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        result, timing, _ = prepare(Path(sys.argv[1]), Path(sys.argv[2]))
        print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
        fit.emit(result)
