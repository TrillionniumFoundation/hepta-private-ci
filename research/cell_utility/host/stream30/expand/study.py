"""No task identifier enters a decision, service payload or published aggregate."""
import asyncio
from collections import Counter
from dataclasses import astuple, replace
from importlib.metadata import version
import json
from pathlib import Path
import random
import sys

from stream_owner import require
from ..trial import offline
from ..connection.model import begin, elapsed
from ..connection.public import DIRECT, schedule
from ..connection.study import get_time, perf, diff
from .model import STRATEGIES, LEARNERS, train, inventory
from .runner import approve, episode
from .worker import start

FIELDS = ("n batches early stored refs legs spills positive need rows filled matched extras ready "
          "second extra expanded policy policy_cpu request request_cpu first_cpu rpc2 rpc2_cpu "
          "second_cpu count_time delivery_time sdk sdk_cpu audit audit_cpu wall host_cpu "
          "desk_cpu reader_cpu desk_bytes reader_bytes max_refs max_legs").split()


def panel(root):
    books, _ = inventory(root, serve=True)
    data = {"first": [], "repeat": []}
    for (j, i, t), series in books.items():
        target = "first" if not t else "repeat"
        for b in series:
            data[target].append((j, i, b))
    for stage, expected in (("first", (32, 53)), ("repeat", (95, 109))):
        require((len(data[stage]), sum(len(b) for _, _, b in data[stage])) == expected,
                "prior legal counts")
    return data


def verify_mode(contract, got, n, seed):
    if contract == "none":
        require(not got, "nothing requested")
    if contract == "all":
        require(got == list(range(n)), "all requested")
    if contract == "half":
        rng = random.Random(seed)
        require(got == [i for i in range(n) if rng.randrange(2)], "half draw")


async def arm(desk, reader, db, data, number, panels, stage, contract, strategy):
    t0, t1 = perf(desk), perf(reader)
    total = Counter()
    init = begin()
    for ordinal, (j, i, batch) in enumerate(data):
        model = panels.get((strategy, j, i))
        require((model is not None) == (strategy in LEARNERS), "requested transfer")
        seed = 91491 + ordinal
        number += 1
        row, chosen = await episode(desk, reader, db, batch, approve(number), strategy, model,
                                    contract, seed)
        verify_mode(contract, chosen, len(batch), seed)
        if contract == "min":
            require(len(chosen) <= 1 and row["filled"] == row["need"] == int(row["positive"] > 0),
                    "one nonempty review")
        total.update(row)
        total["max_refs"] = max(total["max_refs"], row["refs"])
        total["max_legs"] = max(total["max_legs"], row["legs"])
    total["wall"], total["host_cpu"] = elapsed(init)
    total["desk_cpu"], total["desk_bytes"] = diff(desk, t0)
    total["reader_cpu"], total["reader_bytes"] = diff(reader, t1)
    require(not set(total)-set(FIELDS), "unaccounted")
    return number, [total[k] for k in FIELDS]


def guard(desk, reader, db):
    # Approved synthetic demand consisting of one actual public route with a result.
    single = next((leg["origin"], leg["destination"], date) for leg in db.values()
                  for date, item in leg["dates"].items() if item["status"] == "available")
    query = (DIRECT, *single)
    def send(ticket, **kwargs):
        lease = replace(approve(ticket), **kwargs)
        return astuple(lease), desk.call("counts", astuple(lease), [query], ["I"])
    a, result = send(1)
    require(result[1] and result[0][0][0] > 0, "positive")
    require(desk.call("cancel") and desk.call("more", a, [0]) == "denied", "cancel")
    b, _ = send(2)
    changed = list(b)
    changed[2] += 1
    require(desk.call("more", changed, [0]) == "denied" and
            desk.call("more", b, [0]) == "denied", "version retired")
    c, _ = send(3, details=False)
    require(desk.call("more", c, [0]) == "denied", "refused")
    d, _ = send(4, retain=False)
    require(desk.call("more", d, [0])[1][0] == 1, "read again")
    e, _ = send(5)
    expanded = desk.call("more", e, [0])
    require(expanded[0][0][1] and desk.call("more", e, [0]) == "denied", "single use")
    f = astuple(replace(approve(6), eager=False))
    result = desk.call("counts", f, [query], ["D"])
    require(result[0][0][1] is None and desk.call("more", f, [0])[1][0] == 1, "no early result")
    g, blocked = send(7, normal=False)
    require(blocked == "denied", "no read")
    h = astuple(approve(8))
    require(reader.call("choose", h, [1], "all", 13) == [0], "scope")
    require(reader.call("cancel") and reader.call("finish", h, []) == "denied", "consumer cancelled")
    return [True]*8


async def replay(root, frozen):
    init, before = begin(), get_time()
    panels, settings = train(root, approved=True)
    require(settings["registered"] == frozen["registered"], "teaching lock")
    phases = dict(rebuild=elapsed(init))
    t = begin()
    data, db = panel(root), schedule(root)
    phases["load"] = elapsed(t)
    measured = {}
    with start("review", root, phases) as reader, start("flight", root, phases) as desk:
        t = begin()
        checks = guard(desk, reader, db)
        await episode(desk, reader, db, [(DIRECT, "QZZ", "ZZQ", "2024-05-12")],
                      approve(9), "I", None, "all", 111)
        phases["controls"] = elapsed(t)
        number = 9
        for stage, rules in (("first", ("min", "all", "none", "half")), ("repeat", ("min",))):
            for contract in rules:
                for order in (0, 1):
                    for strategy in STRATEGIES[::1-2*order]:
                        number, row = await arm(desk, reader, db, data[stage], number, panels,
                                                stage, contract, strategy)
                        measured[f"{stage}_{contract}_{order}_{strategy}"] = row
    phases["all"] = [*elapsed(init), get_time()-before]
    return dict(columns=FIELDS, checks=checks, timings=phases, results=measured,
                sdk=version("openai-agents"))


def execute(root):
    with offline():
        frozen = json.loads(Path(__file__).with_name("training.json").read_bytes())
        print(json.dumps(asyncio.run(replay(root, frozen)), separators=(",", ":")))


if __name__ == "__main__":
    execute(Path(sys.argv[1]))
