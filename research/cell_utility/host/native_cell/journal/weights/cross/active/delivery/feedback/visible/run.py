"""Only public synthetic repeated tasks. No online account, network or model."""
import asyncio
from collections import Counter, defaultdict
from contextlib import contextmanager
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import opaque, require
from .......execute import Fixture
from ..bulk.run import Builder, add, opened, single
from ..rebind.run import stale, summary
from .adapter import Visible
from .agent import serve
from .approval import approvals

MODES = ("prior", "direct", "peer")
REFUSALS = [(k, 1) for k in ("serve", "observe", "begin", "tool", "terminal")]+[
    ("tool", 2)]+[("item", i) for i in range(1, 6)]


@contextmanager
def context(paths):
    with TemporaryDirectory() as temp, opened(Path(temp), *paths, "join") as owner:
        yield owner


async def no_retry(owner, stamp, task, action, ask, stats, done):
    key = opaque(task)
    with owner.host._transaction():
        require(owner.db.execute("SELECT done FROM claim WHERE task=?", (key,)).fetchone()
                == (int(done),), "task disposition")
    market = Fixture("S")
    previous = owner.meter.copy()
    retry = Visible(owner, stamp, 7, action, task, ask, stats)
    try:
        await serve(retry, market)
    except ValueError as e:
        require(str(e) == "reserved", "known refusal")
    else:
        raise ValueError("unexpected repeated service")
    require(not market.actual and previous == owner.meter, "repeat attempted")
    stats.update(blocked=1)


async def positive(paths, mode, truth):
    out = summary()
    t = clock()
    with context(paths) as owner, single(paths[1], out["shutdown"]) as group:
        builder = Builder()
        phase, meter = out["execution"], out["service"]
        serve_cost = out["agent"] = Counter()
        approval = out["approvals"] = Counter()
        with approvals(mode, approval, permit=True) as ask:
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
                await serve(adapter, market)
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


async def negative(paths, mode, phase, index, effect):
    result = Counter()
    with context(paths) as owner:
        prior = None
        if effect == "source":
            prior = token_hex(32)
            await owner.execute("service", 7, 0, prior, Fixture("S"), approved=True,
                                observe=True, snapshot=owner.compile())
        stamp = owner.compile()
        task = token_hex(32)
        market = Fixture("S" if prior else "D")
        original = owner.meter["feedback_n"]

        def between(stage, n):
            if (stage, n) != (phase, index) or effect in ("deny", "missing"):
                return
            if effect == "reader":
                grant = owner.reader
            else:
                grant = owner.grants[opaque(prior if prior else task)]
            require(owner.revoke(grant[2]) == 1, "live withdrawal")
            result.update(revoked=1)

        denied = (phase, index) if effect == "deny" else None
        fees = Counter()
        with approvals(mode, fees, permit=True, denied=denied, between=between) as request:
            def ask(stage, n):
                decision = request(stage, n)
                if effect == "missing" and (stage, n) == (phase, index):
                    return None
                return decision

            sample = Visible(owner, stamp, 7, 0, task, ask, result)
            await serve(sample, market)
            count = (0 if phase == "serve" else index-1 if phase == "tool" else 2)
            require(result["callbacks"] == result["actual"] == len(market.actual) == count,
                    "unapproved execution")
            require(not sample.learned and result["terminals"] == 0 and sample.served == (count == 2),
                    "wrong disposition")
            if phase == "item":
                require(result["items"] == index-1, "denied getter")
            if phase in ("serve", "begin", "observe"):
                require(result["items"] == 0, "early denial")
            if effect not in ("deny", "missing"):
                require(result["invalidated"] == result["revoked"] == 1, "stale approval")
            require(owner.meter["feedback_n"] == original and not owner.db.execute(
                "SELECT 1 FROM cell_counts").fetchall(), "approval failure must not train")
            await no_retry(owner, stamp, task, 0, ask, result, sample.served)
            result.update(test=1)
            return dict(counts=result, approval=fees)


async def execute(paths):
    accepted = {key: {} for key in MODES}
    for i in range(24):
        truth = ("S", "D")[i % 2]
        order = MODES[i % 3:]+MODES[:i % 3]
        for mode in order:
            add(accepted[mode], await positive(paths, mode, truth))
    denied = {}
    tests = [(k, n, "deny") for k, n in REFUSALS]+[
        ("tool", 1, "reader"), ("tool", 1, "source"), ("tool", 1, "missing"),
        ("tool", 2, "current"), ("terminal", 1, "current"), ("terminal", 1, "missing")]
    for mode in ("direct", "peer"):
        t = clock()
        panel = defaultdict(dict)
        for phase, index, effect in tests:
            key = phase+"_"+effect
            add(panel[key], await negative(paths, mode, phase, index, effect))
        denied[mode] = dict(elapsed_ns=clock()-t, tests=panel)
    return dict(approved=accepted, controls=denied)


def run(*args):
    require(version("openai-agents") == "0.28.0", "SDK")
    paths = tuple(Path(a) for a in args)
    start = clock()
    with offline():
        data = asyncio.run(execute(paths))
    return dict(elapsed_ns=clock()-start, **data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
