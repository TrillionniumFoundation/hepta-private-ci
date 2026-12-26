"""One independent local host per hidden state and query policy. All service arms really run."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as wall

import numpy as np
from host.native_cell.exercise import offline
from stream_owner import require
from ....bridge import opened
from ....execute import Fixture
from ...codec import digest
from .gate import Host
from .lower import possible
from .port import edit, marker, pack, quantize, session
from .tree import Solver, answer, manual, members

POLICIES = ("old", "manual", "seven", "exact")
CONTROLS = ("hand", "frozen", "majority")


def score_set(n):
    return tuple(x for x in range(1 << n) if 3 <= x.bit_count() < n)


def simulator(world, x):
    # Control implementation. Separate from the solver's bitset lookup.
    mask, base, rule = world
    toggle = {"any": (0, 1, 1, 1), "one": (0, 1, 0, 0),
              "parity": (0, 1, 0, 1)}[rule][(x & mask).bit_count()]
    return Fixture("D" if (base+toggle)%2 else "S")


def proof(n):
    start = wall()
    solver = Solver(n)
    lower = (len(solver.hypotheses)-1).bit_length()
    costs = {}
    optimum = None
    for d in sorted({lower, 7, n+2, len(solver.menu)}):
        value = solver.value(solver.universe, d)
        if value.errors == 0 and optimum is None:
            optimum = d
        costs[str(d)] = {"value": value._asdict(), "mean_tree": solver.certificate(d),
                         "worst_tree": solver.certificate(d, worst=True)}
    require(optimum in (6, 8), "unexpected minimum depth")
    independent, nodes = possible(n, lower, n-5)
    require(independent == (n == 5), "independent lower certificate failed")
    return solver, dict(depth=optimum, limits=costs, lower_cache=nodes, independent=independent,
                        model_ns=wall()-start)


async def learn(host, solver, policy, budget, ask, accounting):
    start = wall()
    s = solver.universe
    history = []
    while len(history) < budget and s.bit_count() > 1:
        query_start = wall()
        if policy in ("old", "manual"):
            q = manual(solver, s, policy, history)
        else:
            q = solver.query(s, budget-len(history))
        accounting.update(selection_ns=wall()-query_start)
        if q is None:
            break
        require(q in solver.menu and q not in host.teachers, "bad query")
        _, sign = await host.lesson(q, ask(q), approved=True)
        bit = int(sign > 0)
        s = solver.split(s, q)[bit]
        require(s > 0, "out of family")
        history.append((q, bit))
    host.freeze()
    expense = sum(1+b for _, b in history)
    accounting.update(demos=len(history), reads=expense, singleton=int(s.bit_count() == 1),
                      worlds=1, wall_ns=wall()-start)
    accounting["worst_reads"] = max(accounting["worst_reads"], expense)
    accounting["worst_demos"] = max(accounting["worst_demos"], len(history))
    return [solver.hypotheses[i] for i in members(s)], history


def compile_hypothesis(hypothesis, binary, meter):
    # Extrapolated rows are consequences of the selected hypothesis, not extra feedback.
    mask, base, _ = hypothesis
    first = np.array([[2*z, 2*z, 2*z] for z in marker(mask)]+[[-1, -3, -5]], dtype=float)
    prior = quantize(first, np.array([(1-2*base)/4, 0., 0., 0.]))
    active = list(members(mask))
    anchors = [sum(1 << i for i in active[:k]) for k in range(4)]
    targets = [(x, 2*answer(hypothesis, x)-1) for x in anchors]
    result = edit(binary, prior, targets, meter)
    return result, prior


async def one(folder, worker, cell, binary, solver, optimum, policy, world, stats):
    with opened(folder/"host.sqlite", worker, cell, create=True) as owner, ExitStack() as stack:
        begin = wall()
        host = Host(owner, binary, solver.n, approved=True)
        stats["setup"].update(host_ns=wall()-begin)
        budget = optimum if policy == "exact" else 7
        candidates, history = await learn(host, solver, policy, budget,
                                          lambda q: simulator(world, q), stats["lesson"])
        stats["statistics"].update(owner.meter)
        chosen = candidates[0]
        require(digest(binary.read_bytes()) == host.code, "program changed")
        t = wall()
        weights, frozen = compile_hypothesis(chosen, binary, stats["publish"])
        stats["publish"].update(compile_ns=wall()-t)
        models = {policy: weights}
        if policy == "seven":
            models["frozen"] = frozen
        predict = {}
        for name, raw in models.items():
            bundle = pack(host.stamp, raw)
            host.issue(name, bundle)
            measure = stats["native_"+name]
            measure.update(weights=len(raw), manifests=len(bundle.manifest))
            check = lambda arm=name, selected=bundle: host.check(arm, selected)
            predict[name] = stack.enter_context(session(binary, bundle, check, measure))
            errors = sum((predict[name](x, key="support") > 0) != bool(y) for x, y in history)
            measure.update(support_errors=errors)
            if name == policy:
                require(not errors, "predicted state disagrees with observed evidence")
        if policy == "seven":
            predict["hand"] = lambda x: 2*answer(chosen, x)-1
            predict["majority"] = lambda x: (1 if
                2*sum(answer(h, x) for h in candidates) > len(candidates) else -1)
        for x in score_set(solver.n):
            names = tuple(predict)
            shift = x % len(names)
            for name in names[shift:]+names[:shift]:
                start = wall()
                host.check()
                action = predict[name](x)
                host.check()
                if name == policy:
                    require(action == 2*answer(chosen, x)-1, "native differs from representative")
                now = wall()
                calls = await host.serve(x, action, token_hex(32), simulator(world, x), approved=True)
                stats[name].update(tasks=1, reads=calls, errors=calls-1, done=1,
                                   predict_ns=now-start, total_ns=wall()-start)
        # Consult identity only in the evaluator, after the last forecast.
        require(world in candidates, "inconsistent simulated evidence")
        stats["lesson"].update(wrong_state=int(chosen != world))


async def run_dimension(parent, worker, cell, binary, n):
    engine, cert = proof(n)
    sets = {kind: defaultdict(Counter) for kind in POLICIES}
    for index, hidden in enumerate(engine.hypotheses):
        shift = index % len(POLICIES)
        for policy in POLICIES[shift:]+POLICIES[:shift]:
            with TemporaryDirectory(dir=parent) as tmp:
                await one(Path(tmp), worker, cell, binary, engine, cert["depth"], policy,
                          hidden, sets[policy])
    for name in ("seven", "exact"):
        limit = str(7 if name == "seven" else cert["depth"])
        expected = cert["limits"][limit]["mean_tree"]
        actual = sets[name]["lesson"]
        require((actual["wrong_state"], actual["reads"], actual["demos"], actual["worst_reads"]) ==
                (expected["errors"], expected["reads"], expected["demos"], expected["worst"]),
                "measured SDK costs disagree with tree")
    return dict(certificate=cert, runs=sets)


def run(worker, cell, binary):
    start = wall()
    require(version("openai-agents") == "0.28.0", "SDK pin")
    with TemporaryDirectory() as parent, offline():
        result = {str(n): asyncio.run(run_dimension(parent, Path(worker), Path(cell),
                                                    Path(binary), n)) for n in (5, 6)}
    return dict(sdk=version("openai-agents"), elapsed_ns=wall()-start, dimensions=result)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=2))
