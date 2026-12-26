"""Predeclared paired schedule experiment. Emit aggregate measurements only."""
import asyncio
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as wall, process_time_ns as cpu

from host import LEARN, SHADOW
from host.native_cell.exercise import offline
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.flex.agent import search
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.flex.market import Market, cases
from .bridge import majority, opened
from .execute import apply, files, lifecycle, stable, teach


def cost(market, t0, c0, t, c):
    # market.close accounts separately for control bytes and finishes the process.
    elapsed, local_cpu = wall()-t, cpu()-c
    traffic = market.close()
    return dict(service_ns=elapsed, host_cpu_ns=local_cpu,
                whole_ns=wall()-t0, whole_host_cpu_ns=cpu()-c0, wire=traffic)


def verify(histories, timing):
    requests = sum(map(len, histories))
    require(requests == timing["wire"]["host"]["requests"] ==
            timing["wire"]["service"]["requests"], "request identity")
    return dict(tasks=len(histories), calls=requests, one=sum(len(x)==1 for x in histories),
                found=sum("Y" in x for x in histories), **timing)


async def teaching(directory, side, pairs, owner, grant):
    t0, c0 = wall(), cpu()
    market = Market(directory, side, approved=True)
    histories, changes = [], 0
    try:
        t, c = wall(), cpu()
        reader = owner.allow(SHADOW, approved=True)
        choice = owner.project(reader)
        for pair in pairs:
            log = await teach(owner, grant, market, pair, token_hex(32), approved=True)
            histories.append(log)
            previous = choice
            choice = owner.project(reader)
            require(choice.calls == 2 and choice.replayed == previous.revision, "prefix only")
            changes += int(choice.action != previous.action)
        fresh = owner.reopen(reader)
        require(stable(choice) == stable(fresh), "cold reader agrees")
        _, gen, votes = owner.inspect(reader)
        require(votes == "".join("S" if len(x) == 1 else "D" for x in histories), "teaching")
        require(fresh.action == majority(votes), "majority")
    finally:
        timing = cost(market, t0, c0, t, c)
    result = verify(histories, timing)
    result.update(votes=Counter(votes), changes=changes, native=dict(owner.meter),
                  durable=files(owner.path.parent/gen), host_files=files(owner.path.parent))
    return result, reader, fresh, votes


async def score(directory, side, pairs, name, local, cold, votes):
    t0, c0 = wall(), cpu()
    market = Market(directory, side, approved=True)
    histories = []
    try:
        t, c = wall(), cpu()
        for pair in pairs:
            if name in ("cell", "cold"):
                owner, reader, choice = local if name == "cell" else cold
                action = choice.action
                log = await apply(owner, reader, choice, market, pair, token_hex(32), approved=True)
            else:
                action = majority(votes) if name == "majority" else name
                order = pair if action == "S" else pair[::-1]
                log = await search(market, order, approved=True)
            histories.append(log)
    finally:
        timing = cost(market, t0, c0, t, c)
    return dict(action=action, **verify(histories, timing)), histories


async def panel(directory, side, folder, worker, cell):
    mini = directory == "--synthetic"
    pairs = [p[1:] for p in cases(side, mini)]
    n = 4 if mini else 16
    first, second = folder/"trained", folder/"reset"
    first.mkdir(mode=0o700)
    second.mkdir(mode=0o700)
    with opened(first/"owner.sqlite", worker, cell, create=True) as owner, opened(
            second/"owner.sqlite", worker, cell, create=True) as reset:
        start = wall()
        grant = owner.allow(LEARN, approved=True)
        teacher, reader, fresh, votes = await teaching(directory, side, pairs[:n], owner, grant)
        teacher["include_grant_ns"] = wall()-start
        blank = reset.allow(SHADOW, approved=True)
        cold = (reset, blank, reset.project(blank))
        local = (owner, reader, fresh)
        results, logs, differences = {}, {}, {}
        names = ["cell", "S", "majority", "D", "cold"]
        for name in (names if side == 0 else names[::-1]):
            results[name], logs[name] = await score(directory, side, pairs[n:], name,
                                                    local, cold, votes)
        require(logs["cold"] == logs["S"] and logs["cell"] == logs["majority"],
                "cold and majority controls")
        for name in names:
            diff = Counter()
            for actual, other in zip(logs["cell"], logs[name], strict=True):
                require(("Y" in actual) == ("Y" in other), "terminal mismatch")
                diff[len(other)-len(actual)] += 1
            differences[name] = dict(saved=diff[1], extra=diff[-1], equal=diff[0])
        return dict(teacher=teacher, controls=results, cell_effect=differences,
                    reset_native=reset.meter, after_cell=files(first),
                    after_cold=files(second))


async def run(directory, worker, cell, tmp):
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    results = {}
    for i in range(3):
        path = tmp/str(i)
        path.mkdir(mode=0o700)
        if i == 0:
            results["lifecycle"] = await lifecycle(path, worker, cell)
        else:
            results["side"+str(i-1)] = await panel(directory, i-1, path, worker, cell)
    return dict(sdk=version("openai-agents"), synthetic=directory == "--synthetic",
                worker_bytes=worker.stat().st_size, cell_bytes=cell.stat().st_size, **results)


def main(directory, worker, cell):
    t = wall()
    with TemporaryDirectory() as tmp, offline():
        result = asyncio.run(run(directory, Path(worker).resolve(), Path(cell).resolve(), Path(tmp)))
    result.update(elapsed_ns=wall()-t)
    return result


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:]), indent=2, sort_keys=True))
