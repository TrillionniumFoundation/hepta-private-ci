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
from ..visible.run import context, no_retry, positive
from .resume import resume


async def native(paths, truth):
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
                await resume(adapter, market, out.setdefault("native", Counter()))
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


CASES = {
    "deny_first": (("tool", 1), 0, False),
    "deny_second": (("tool", 2), 1, False),
    "repeat_proposal": (("tool", 1), 0, False),
    "withdraw_during": (None, 0, False),
    "stale_source": (None, 0, False),
    "withdraw_after_first": (None, 0, False),
    "withdraw_after_second": (None, 1, False),
    "decline_observation": (("observe", 1), 2, True),
    "decline_item": (("item", 2), 2, True),
    "decline_terminal": (("terminal", 1), 2, True),
    "withdraw_terminal": (None, 2, True),
    "missing_receipt": (None, 2, True),
}


async def control(paths, case):
    denied, calls, served = CASES[case]
    with context(paths) as owner:
        task, prior = token_hex(32), token_hex(32)
        if case == "stale_source":
            await owner.execute("service", 7, 0, prior, Fixture("S"), approved=True,
                                observe=True, snapshot=owner.compile())
        before = owner.compile()
        initial = owner.meter["feedback_n"]
        market = Fixture("S" if case == "stale_source" else "D")
        agent, cost, native = Counter(), Counter(), Counter()

        def revoke(target):
            require(owner.revoke(owner.grants[opaque(target)][2]) == 1, "withdrawal")
            agent.update(withdrawn=1)

        def between(stage, n):
            if (stage, n) == ("tool", 1):
                if case == "withdraw_during":
                    revoke(task)
                if case == "stale_source":
                    revoke(prior)
            if stage == "terminal" and case == "withdraw_terminal":
                revoke(task)

        def after(n):
            if (case, n) in (("withdraw_after_first", 1), ("withdraw_after_second", 2)):
                revoke(task)

        with approvals("peer", cost, permit=True, denied=denied, between=between) as ask:
            trial = Visible(owner, before, 7, 0, task, ask, agent)
            try:
                await resume(trial, market, native, extra=case == "repeat_proposal", after=after,
                             incomplete=case == "missing_receipt", audit_shape=True)
            except ValueError as error:
                require(case == "missing_receipt" and str(error) == "missing approval receipt",
                        "unexpected rejection")
                native.update(incomplete=1)
            require(native["incomplete"] == int(case == "missing_receipt"), "missing evidence")
            require(calls == len(market.actual) == agent["actual"] == agent["callbacks"]
                    and trial.served == served and not trial.learned, "unexpected action")
            require(owner.meter["feedback_n"] == initial and not owner.db.execute(
                "SELECT 1 FROM cell_counts").fetchall(), "no unauthorized learning")
            await no_retry(owner, before, task, 0, ask, agent, served)
        return dict(agent=agent, native=native, approvals=cost)


async def execute(paths):
    arms = {"before": {}, "resume": {}}
    pairs = Counter()
    for i in range(24):
        truth = ("S", "D")[i % 2]
        order = ("before", "resume") if (i//2) % 2 == 0 else ("resume", "before")
        observed = {}
        for name in order:
            r = await (native(paths, truth) if name == "resume" else positive(paths, "peer", truth))
            observed[name] = r
            add(arms[name], r)
        a, b = observed["before"], observed["resume"]
        require(a["agent"] == b["agent"] and a["checks"] == b["checks"], "matched trials")
        for key in ("questions", "sent", "received"):
            require(a["approvals"][key] == b["approvals"][key], "same decision budget")
        pairs.update(n=1, sdk_faster=int(a["service"]["sdk_ns"] > b["service"]["sdk_ns"]),
                     all_faster=int(a["elapsed_ns"] > b["elapsed_ns"]))
    start = clock()
    controls = {key: await control(paths, key) for key in CASES}
    return dict(arms=arms, pairs=pairs, controls=controls, control_ns=clock()-start)


def run(*args):
    require(version("openai-agents") == "0.28.0", "SDK")
    paths = tuple(Path(a) for a in args)
    t = clock()
    with offline():
        data = asyncio.run(execute(paths))
    return dict(elapsed_ns=clock()-t, **data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
