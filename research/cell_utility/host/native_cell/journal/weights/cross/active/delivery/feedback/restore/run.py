"""Paired dispatch and native SDK interruption in fresh local hosts."""
import asyncio
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import sys
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import opaque, require
from .......execute import Fixture
from ..bulk.run import Builder, add, single
from ..rebind.run import stale, summary
from ..visible.adapter import Visible
from ..visible.approval import approvals
from ..visible.run import context, no_retry
from ..interrupt.run import native
from .drive import restore
from .scope import Scope


async def recovered(paths, truth):
    out = summary()
    t = clock()
    with context(paths) as owner, single(paths[1], out["shutdown"]) as group:
        builder = Builder()
        phase, meter = out["execution"], out["service"]
        serve_cost = out["agent"] = Counter()
        approval = out["approvals"] = Counter()
        with approvals("peer", approval, permit=True) as ask:
            before, kind = builder.compile(owner, group, phase)
            initial = before.bundle.weights
            require(kind == "first", "cold")
            tasks = []
            for i in range(2):
                first = group.read(owner, before, 7, phase)
                require(first == int(i == 1 and truth == "D"), "unexpected first action")
                group.retire(owner, before, phase, permit_hold=True)
                task, market = token_hex(32), Fixture(truth)
                adapter = Visible(owner, before, 7, first, task, ask, serve_cost)
                s = clock()
                await restore(adapter, market, out.setdefault("native", Counter()))
                meter.update(sdk_ns=clock()-s, tasks=1)
                require(adapter.served and adapter.learned and
                        market.actual == (["S", "D"] if truth == "D" and i == 0 else [truth]),
                        "wrong actual service")
                meter.update({("first_reads", "repeat_reads")[i]: len(market.actual)})
                tasks.append((task, first))
                stale(owner, before)
                current, kind = builder.compile(owner, group, phase)
                require(kind == ("changed" if i == 0 else "same")
                        and current.bundle.pin != before.bundle.pin and current.count == i+1,
                        "publication")
                before = current
            require(owner.meter["feedback_n"] == 2, "two learns")
            out["feedback"].update(owner.meter)
            audit = out["withdrawal"]
            for i, (task, _) in enumerate(tasks):
                group.retire(owner, before, audit, permit_hold=True)
                builder.incremental.clear()
                owner.retract(task)
                stale(owner, before)
                current, kind = builder.compile(owner, group, audit, withdrawal=True)
                require(kind == ("same" if i == 0 else "changed")
                        and current.bundle.pin != before.bundle.pin
                        and current.bundle.stamp.source != before.bundle.stamp.source
                        and current.count == 1-i, "independent source")
                require((current.bundle.weights == initial) == (i == 1), "restoration")
                action = group.read(owner, current, 7, audit)
                require(action == int(i == 0 and truth == "D"), "post-withdrawal decision")
                await no_retry(owner, current, task, action, ask, out["checks"], True)
                out["checks"].update(withdrawals=1, invalid=1)
                before = current
    out["elapsed_ns"] = clock()-t
    return out


def distinct():
    # Same method, slot and input. The invocation scopes are separate.
    a, b = Scope(), Scope()
    left = a.call(1)
    right = b.call(1)
    require(left.name == right.name and left.arguments == right.arguments
            and left.call_id != right.call_id, "different serial")
    proof = a.issue(left, 1)
    result = Counter()
    try:
        b.match(left, 1)
    except ValueError:
        result.update(rejected_invocation=1)
    # Even with numerically equal labels, a receipt from a distinct task is not valid.
    other = Scope()
    other.sequence = a.sequence
    original = other.issue(other.call(1), 1)
    require(original.raw == proof.raw and original.scope is not proof.scope, "paired control")
    try:
        other.consume(proof, 1)
    except ValueError:
        result.update(rejected_scope=1)
    other.consume(original, 1)
    try:
        other.consume(original, 1)
    except ValueError:
        result.update(rejected_repeat=1)
    require(sum(result.values()) == 3, "substitution")
    return result


async def control(paths, case):
    with context(paths) as owner:
        before = owner.compile()
        task = token_hex(32)
        meter, fees, sdk = Counter(), Counter(), Counter()
        denied = {"deny": ("tool", 1), "terminal": ("terminal", 1)}.get(case)

        def between(stage, ordinal):
            if case == "withdraw" and stage == "tool" and ordinal == 2:
                require(owner.revoke(owner.grants[opaque(task)][2]) == 1, "withdraw")

        with approvals("peer", fees, permit=True, denied=denied, between=between) as ask:
            sample = Visible(owner, before, 7, 0, task, ask, meter)
            market = Fixture("D")
            try:
                await restore(sample, market, sdk, incomplete=case == "incomplete")
            except ValueError as error:
                require(case == "incomplete" and str(error) == "missing receipt", "rejection cause")
                meter.update(missing=1)
            expected = dict(deny=0, withdraw=1, terminal=2, incomplete=2)[case]
            require(expected == len(market.actual) == meter["callbacks"] == meter["actual"]
                    and sample.served == (expected == 2) and not sample.learned,
                    "unexpected action")
            require(not owner.meter["feedback_n"] and not owner.db.execute(
                "SELECT 1 FROM cell_counts").fetchall(), "unexpected feedback")
            await no_retry(owner, before, task, 0, ask, meter, sample.served)
        return dict(agent=meter, sdk=sdk, approvals=fees)


async def panel(paths):
    study = {"live": {}, "restored": {}}
    pairs = Counter()
    for i in range(24):
        truth = ("S", "D")[i % 2]
        order = ("live", "restored") if (i//2) % 2 == 0 else ("restored", "live")
        values = {}
        for name in order:
            fn = native if name == "live" else recovered
            values[name] = await fn(paths, truth)
            add(study[name], values[name])
        a, b = values["live"], values["restored"]
        require(a["agent"] == b["agent"] and a["checks"] == b["checks"], "paired trials")
        for key in ("questions", "sent", "received"):
            require(a["approvals"][key] == b["approvals"][key], "decision budget")
        pairs.update(n=1, sdk_faster=int(a["service"]["sdk_ns"] > b["service"]["sdk_ns"]),
                     all_faster=int(a["elapsed_ns"] > b["elapsed_ns"]))
    controls = {key: await control(paths, key) for key in ("deny", "withdraw", "terminal", "incomplete")}
    return dict(arms=study, pairs=pairs, controls=controls, scope=distinct())


def run(*args):
    require(version("openai-agents") == "0.28.0", "SDK")
    paths = tuple(Path(p) for p in args)
    start = clock()
    with offline():
        data = asyncio.run(panel(paths))
    return dict(elapsed_ns=clock()-start, **data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
