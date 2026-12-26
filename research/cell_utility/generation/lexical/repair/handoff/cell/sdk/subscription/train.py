"""The broker holds only public simulations. It reports advice before any donor model."""
import asyncio
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

import numpy as np

from host.native_cell.exercise import offline
from .......data import require
from ..... import fit, simulator as sim
from .....context.explore import pack, unpack
from ....learn import initial, learn, coverage
from ...train import check_tables
from ..adapter import trial
from ..accounting.score import LocalRule
from ..marginal.train import Teaching
from ..marginal.protocol import COUNTERS
from .policy import CHOICES, N, R, RATIOS, approved, plan, donors

HERE = Path(__file__).resolve().parent
LAYERS = tuple(tuple(k for k in range(512) if k.bit_count() == n) for n in range(10))


def order():
    return [int(i%R) for i in np.random.default_rng(610733).permutation(N)]


def split():
    return np.split(np.random.default_rng(405067).permutation(161), (81, 121))


def independent(example, stats):
    """No hand policy, diagnostic features, criteria or teacher output enter this search."""
    for layer in LAYERS:
        feasible = []
        for mask in layer:
            user = example.copy()
            for i in range(9):
                if mask & (1 << i):
                    user.request(i)
            if user.available():
                feasible.append(mask)
        stats.update(copies=len(layer), probes=len(layer),
                     operations=len(layer)*layer[0].bit_count())
        if feasible:
            require(len(feasible) == 1, "unique shortest public simulation result")
            return feasible[0]
    raise ValueError("no feasible public simulation outcome")


class SearchTeacher(LocalRule):
    def __init__(self, example, counts):
        super().__init__()
        self.example, self.counts = example, counts

    def serve(self, answers, apply):
        start = wall()
        mask = independent(self.example, self.counts)
        self.counts["ns"] += wall()-start
        return "committed", apply((mask,))


async def teach(samples):
    evidence = {}
    totals = {k: Counter() for k in ("local", "A", "B")}
    probes = Counter()
    teacher_audit = Counter()
    for name, indices in zip(totals, split(), strict=True):
        for index in indices:
            example = samples[index]
            teacher = SearchTeacher(example, probes) if name == "B" else LocalRule()
            site = Teaching(example)
            run = await trial(teacher, site, "full")
            require(run.status == "completed" and site.reported, "actual demonstration")
            chosen = sum(1 << i for i in site.done)
            evidence[index] = (run.view.bits, learn(initial(), run.view.bits, chosen, site.reported))
            totals[name].update(tasks=1, questions=5, requests=6+len(site.done))
            totals[name].update({k: run.stats[k] for k in COUNTERS})
            # Only after the independent teacher, execution and local learning have finished.
            require(site.user.terminal(), "public teaching assertion")
            if name == "B":
                control = example.copy()
                expected = fit.hand(control.read())
                for i in fit.SUBSETS[expected]:
                    control.request(i)
                require(control.available() and control.terminal(), "reference goal")
                teacher_audit.update(tasks=1, requests=6+expected.bit_count(),
                                     wrong_actions=int(expected != chosen),
                                     drift=int(site.user.world.user_tools.db != control.world.user_tools.db))
    return evidence, totals, probes, teacher_audit


def sufficient(local, x):
    """Every unresolved pair must have a witness among the offered answer vectors."""
    if not x:
        return bool((local.sum(axis=1) == 1).all())
    d = fit.dictionary(np.asarray(x, bool))
    for mask in local:
        if np.unique(d[:, mask], axis=1).shape[1] != int(mask.sum()):
            return False
    return True


def propose(evidence, seed):
    rng = np.random.default_rng(408877+seed)
    own, a, b = (rng.permutation(x) for x in split())
    groups = dict(L=own[:4], M=own[:8], A=a[:2], B=b[:2])
    def combine(ids):
        return np.logical_and.reduce([evidence[i][1] for i in ids])
    local = combine(groups["L"])
    flags = 0
    for j, k in enumerate(CHOICES):
        x = [evidence[i][0] for donor in ("A", "B") if donor in k for i in groups[donor]]
        flags |= int(sufficient(local, x)) << j
    return flags, {k: combine(v) for k, v in groups.items()}


def teaching_service(repo):
    start = wall()
    old, _ = fit.sources(repo)
    r = sim.inventory(repo, old)[0]
    lib = sim.classes(repo)
    examples = [sim.Local(lib, item) for item in r["four"]+r["many"]]
    require(len(examples) == 161, "large disjoint teaching population")
    mid = wall()
    with offline():
        evidence, service, probes, audit = asyncio.run(teach(examples))
    ns = probes.pop("ns")
    end = wall()
    decisions = [propose(evidence, s) for s in range(R)]
    writer = sys.stdout.buffer
    writer.write(bytes(f for f, _ in decisions))
    writer.flush()
    # The recipient commits one package per repeat before it can see any offered model.
    choices = sys.stdin.buffer.read(R)
    require(len(choices) == R, "prior selection received")
    for selected in (True, False):
        for code, (_, model) in zip(choices, decisions, strict=True):
            for key in ("L", "A", "B", "M"):
                if (key in CHOICES[code]) == selected:
                    writer.write(pack(model[key]))
        writer.flush()
    record = json.dumps(dict(service=service, probes=probes, independent_check=audit),
                        sort_keys=True, separators=(",", ":")).encode("ascii")
    for stamp in (mid-start, end-mid, ns):
        writer.write(stamp.to_bytes(8, "little"))
    writer.write(record)


def prepare(repo, binary):
    start = wall()
    schedule = order()
    with subprocess.Popen([sys.executable, "-B", "-m",
                           "generation.lexical.repair.handoff.cell.sdk.subscription.train",
                           "broker", str(repo)], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        flags = p.stdout.read(R)
        require(len(flags) == R, "complete advice")
        plans = {ratio: plan(flags, schedule, ratio) for ratio in RATIOS}
        selected = plans["1"]
        p.stdin.write(bytes(CHOICES.index(k) for k in selected))
        p.stdin.close()
        rows = [dict() for _ in range(R)]
        receipt = sha256(flags)
        for primary in (True, False):
            for i, name in enumerate(selected):
                for k in ("L", "A", "B", "M"):
                    if (k in name) == primary:
                        payload = p.stdout.read(21)
                        require(len(payload) == 21, "one aggregate model")
                        rows[i][k] = unpack(payload)
                        receipt.update(payload)
        times = [int.from_bytes(p.stdout.read(8), "little") for _ in range(3)]
        raw = p.stdout.read()
        p.stdout.close()
        require(p.wait() == 0, "teaching process")
        totals = json.loads(raw)
    t = wall()
    candidates = []
    approved_counts = Counter()
    for code, item in zip(flags, rows, strict=True):
        local = item["L"]
        row = dict(L=local, M=item["M"], LA=local & item["A"], LB=local & item["B"],
                   LAB=local & item["A"] & item["B"])
        for k in CHOICES:
            complete = coverage(row[k]) == 256
            require(complete == approved(code, k), "blind certificate agrees with learned masks")
            approved_counts[k] += int(complete)
        candidates.append(row)
    tables = {}
    for k in CHOICES+("M",):
        tables[k] = check_tables(binary, [(row[k],)*3 for row in candidates])
    use = sum(donors(k) for k in selected)
    totals.update(digest=receipt.hexdigest(), coverage=approved_counts, tables=tables,
                  schedules={r: Counter(v) for r, v in plans.items()},
                  bytes=dict(offer=R, decision=R, selected_donors=21*use, local=21*R,
                             controls=21*(3*R-use), timing=24, receipts=len(raw)))
    timing = dict(setup_ns=times[0], teaching_and_audit_ns=times[1], search_ns=times[2],
                  broker_ns=t-start, native_tables_ns=wall()-t)
    return totals, timing, candidates, plans


if __name__ == "__main__":
    if sys.argv[1] == "broker":
        teaching_service(Path(sys.argv[2]))
    else:
        data, timers, _, _ = prepare(Path(sys.argv[1]), Path(sys.argv[2]))
        print(json.dumps(timers, indent=2, sort_keys=True), file=sys.stderr)
        fit.emit(data)
