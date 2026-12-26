"""Three independent teaching processes. Only fixed joint statistics leave a worker."""
import asyncio
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall
from types import SimpleNamespace

import numpy as np

from host.native_cell.exercise import offline
from .......data import require
from ..... import fit, simulator as sim
from .....context.explore import pack, unpack
from .....queries.audit import protected
from ....learn import initial, learn, coverage
from ..adapter import trial
from ..accounting.score import LocalRule
from .protocol import COUNTERS, N, R

HERE = Path(__file__).resolve().parent
CELLS = {"local": {"L": 4, "M": 8}, "A": {"A": 2}, "B": {"B": 2}}


def roster():
    order = np.random.default_rng(655769).permutation(82)
    return dict(zip(CELLS, np.split(order, (41, 61))))


def selection(seed):
    rng = np.random.default_rng(660037+seed)
    return {k: rng.permutation(v) for k, v in roster().items()}


def seeds():
    return [int(i%R) for i in np.random.default_rng(991231).permutation(N)]


class Teaching:
    def __init__(self, example):
        self.user = example.copy()
        self.done = []
        self.fixed = protected(self.user)
        self.target = self.user.world.tools.db.model_dump()

    def ask(self):
        return SimpleNamespace(bits=self.user.read(), abroad=False, preference=False, count=5)

    def change(self, slot):
        self.user.request(slot)
        self.done.append(slot)
        require(protected(self.user) == self.fixed and self.user.world.tools.db.model_dump() == self.target,
                "normal mock teaching")

    def verify(self):
        self.reported = self.user.available()


async def teach(users):
    per, total = {}, Counter()
    for index, example in users.items():
        site = Teaching(example)
        session = await trial(LocalRule(), site, "full")
        counts = session.stats
        require(session.status == "completed" and counts["checks"] == 1
                and len(site.done) == counts["writes"] and site.reported,
                "completed approved demonstration")
        chosen = sum(1 << i for i in site.done)
        # Construct local training evidence from actual approved effects and the visible report.
        per[index] = (learn(initial(), session.view.bits, chosen, site.reported), 6+len(site.done))
        require(site.user.terminal(), "audit after teaching")
        total.update({k: counts[k] for k in COUNTERS})
        total.update(tasks=1, questions=5, requests=per[index][1])
    return per, total


def endpoint(repo, name):
    old, _ = fit.sources(repo)
    train = sim.inventory(repo, old)[0]["train"]
    lib = sim.classes(repo)
    users = {i: sim.Local(lib, train[i]) for i in roster()[name]}
    with offline():
        evidence, total = asyncio.run(teach(users))
    samples = Counter()
    for seed in range(R):
        order = selection(seed)[name]
        for key, n in CELLS[name].items():
            masks, cost = zip(*(evidence[i] for i in order[:n]))
            sys.stdout.buffer.write(pack(np.logical_and.reduce(masks)))
            samples[key] += sum(cost)
    sys.stdout.buffer.write(json.dumps(dict(services=total, selected_requests_sum32=samples),
                                       sort_keys=True, separators=(",", ":")).encode("ascii"))


def prepare(repo):
    start = wall()
    endpoints, supplied = {}, [dict() for _ in range(R)]
    overhead = models = 0
    proof = sha256()
    for node, entries in CELLS.items():
        data = subprocess.check_output([sys.executable, "-B", "-m",
            "generation.lexical.repair.handoff.cell.sdk.marginal.train", "worker", str(repo), node])
        offset = 0
        for trial_data in supplied:
            for key in entries:
                trial_data[key] = unpack(data[offset:offset+21])
                offset += 21
        proof.update(data[:offset])
        models += offset
        overhead += len(data)-offset
        endpoints[node] = json.loads(data[offset:])
    require(sum(v["services"]["requests"] for v in endpoints.values()) == 733,
            "ordinary teaching expense")
    masks, totals = [], Counter()
    for v in supplied:
        live = dict(L=v["L"], LA=v["L"] & v["A"], LB=v["L"] & v["B"],
                    LAB=v["L"] & v["A"] & v["B"], M=v["M"])
        totals.update({k: coverage(m) for k, m in live.items()})
        masks.append(live)
    report = dict(training=endpoints, model_bytes=models, totals_bytes=overhead,
                  coverage_sum32=totals, identity=proof.hexdigest())
    return report, wall()-start, masks


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        endpoint(Path(sys.argv[2]), sys.argv[3])
    else:
        report, elapsed, _ = prepare(Path(sys.argv[1]))
        print(json.dumps(dict(training_ns=elapsed)), file=sys.stderr)
        fit.emit(report)
