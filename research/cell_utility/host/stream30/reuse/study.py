"""Confirm-before-reuse and equal-output baselines. Never prefetch a route."""
import asyncio
from collections import Counter
from dataclasses import astuple, replace
from importlib.metadata import version
import json
from pathlib import Path
import sys

from stream_owner import require
from ..trial import offline
from ..connection.model import begin, elapsed
from ..connection.public import DIRECT, CONNECTION, schedule
from ..connection.study import get_time
from .service import STYLES, Scope
from .projection import panels
from .worker import launch
from .runner import run_batch

STEPS = ("calls runners empty scans prior same slots size lookup lookup_cpu sdk sdk_cpu rpc rpc_cpu "
         "verify verify_cpu settle settle_cpu wall host_cpu service_cpu sent received").split()


def grant(epoch, contract, strategy):
    return Scope(epoch, 1, epoch, contract, strategy, True, True, True, True)


def combine(tally, row):
    for k, v in row.items():
        if k in ("slots", "size"):
            tally[k] = max(tally[k], v)
        else:
            tally[k] += v


def reconcile(row, bound, strategy):
    cost = Counter(bound)
    merged = cost["same"] if strategy != "raw" else 0
    prior = cost["lru"+str(STYLES[strategy])]
    require(row["calls"] == cost["n"] and row["runners"] == cost["batches"] and
            row["empty"] == cost["n_empty"] and row["same"] == merged and row["prior"] == prior and
            row["scans"] == cost["n"]-merged-prior and row["slots"] <= max(0, STYLES[strategy]),
            "legal execution count")
    require(not set(row)-set(STEPS), "unaccounted item")


async def arm(wire, next_epoch, group, contract, strategy, episodes, db, counts):
    tally = Counter()
    initial = wire.call("meter")
    tx, rx = wire.tx, wire.rx
    start = begin()
    for episode in episodes:
        for stage in episode:
            scope = grant(next_epoch, contract, strategy)
            next_epoch += 1
            require(wire.call("open", *astuple(scope)) is True, "admit")
            for seq, keys in enumerate(stage, 1):
                row = await run_batch(wire, scope, seq, keys, db)
                combine(tally, row)
            require(wire.call("close") is True, "retire")
    tally["wall"], tally["host_cpu"] = elapsed(start)
    tally["service_cpu"] = wire.call("meter")-initial
    tally["sent"], tally["received"] = wire.tx-tx, wire.rx-rx
    reconcile(tally, counts[group]["bounds"], strategy)
    return next_epoch, [tally[k] for k in STEPS]


async def controls(wire, db, first=1):
    # Only synthetic, deliberately non-routable keys in the pinned public schedule.
    a = (DIRECT, "QZZ", "ZZQ", "2024-05-12")
    b = (CONNECTION, *a[1:])
    out, epoch = {}, first
    for contract in ("count", "full"):
        initial = grant(epoch, contract, "one")
        wire.call("open", *astuple(initial))
        both = await run_batch(wire, initial, 1, (b, a, a), db)
        cached = await run_batch(wire, initial, 2, (a,), db)
        require((both["same"], cached["prior"]) == (1, 1), "empty result reusable")
        for stale in (replace(initial, read=False), replace(initial, version=2),
                      replace(initial, stage=initial.stage+1), replace(initial, review=False)):
            require(wire.call("read", astuple(stale), 3, (a,)) == "denied", "lease mismatch")
        # Revoke after a computation with no accepted result.
        _, pending = wire.call("read", astuple(initial), 3, (b,))
        require(pending[0] == 1 and wire.call("close") is True, "drop pending")
        require(wire.call("settle", astuple(initial), 3, True) == "denied", "revoked pending")
        require(wire.call("read", astuple(initial), 4, (a,)) == "denied", "revoked hit")
        epoch += 1
        changed = replace(grant(epoch, contract, "one"), version=2)
        wire.call("open", *astuple(changed))
        retry = await run_batch(wire, changed, 1, (a,), db, confirm=False)
        require(retry["scans"] == 1 and retry["size"] == 0 and
                wire.call("read", astuple(changed), 2, (a,)) == "denied", "no acceptance")
        epoch += 1
        disabled = replace(grant(epoch, contract, "four"), merge=False, reuse=False)
        wire.call("open", *astuple(disabled))
        no_share = await run_batch(wire, disabled, 1, (a, a), db)
        no_reuse = await run_batch(wire, disabled, 2, (a,), db)
        require(no_share["scans"] == 2 and no_reuse["scans"] == 1 and not no_share["slots"], "disabled")
        wire.call("close")
        epoch += 1
        out[contract] = dict(runners=5, same=both["same"], prior=cached["prior"], refused=7,
                             renewed_scans=retry["scans"], no_grants_scans=no_share["scans"]+no_reuse["scans"])
    return out, epoch


async def measure(root):
    initial, before = begin(), get_time()
    phases, result = {}, {}
    counts = json.loads(Path(__file__).with_name("counts.json").read_bytes())
    data = panels(root)
    require(all(dict(values[1]) == counts[k]["coverage"] for k, values in data.items()), "trial coverage")
    phases["inputs"] = elapsed(initial)
    t = begin()
    db = schedule(root)
    phases["reference"] = elapsed(t)
    with launch(root, phases) as wire:
        t = begin()
        control, epoch = await controls(wire, db)
        phases["control"] = elapsed(t)
        actions = [(contract, strategy) for contract in ("full", "count") for strategy in STYLES]
        for key, (episodes, _) in data.items():
            for order in (0, 1):
                for contract, strategy in (actions[::-1] if order else actions):
                    label = f"{key}_{order}_{contract}_{strategy}"
                    epoch, result[label] = await arm(wire, epoch, key, contract, strategy, episodes, db, counts)
    phases["all"] = [*elapsed(initial), get_time()-before]
    return dict(columns=STEPS, sdk=version("openai-agents"), controls=control, timings=phases, results=result)


def execute(root):
    with offline():
        print(json.dumps(asyncio.run(measure(root)), separators=(",", ":")))


if __name__ == "__main__":
    execute(Path(sys.argv[1]))
