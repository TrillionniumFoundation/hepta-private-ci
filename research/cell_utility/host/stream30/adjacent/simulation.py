"""The review policy is a simulated condition, separate from the neighboring-batch analysis."""
import asyncio
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import sys

from stream_owner import require
from ..trial import offline
from ..connection.model import begin, elapsed
from ..connection.public import schedule
from ..connection.study import get_time, perf, diff
from ..expand.model import train
from ..expand.runner import approve, episode
from ..expand.study import FIELDS, panel, guard
from ..expand.worker import start
from .short import MODES, resolve, Capture, launch

PARTS = ("single0", "single1", "wide0", "wide1", "wide2")
KEYS = ("batches n positive rows early matched extra expanded second used misses gain").split()


def add(groups, probe, chosen, row):
    width, positives = len(probe.flags), sum(probe.flags)
    group = ("single" if width == 1 else "wide")+str(min(2, positives))
    require(width == row["n"] and len(chosen) == row["filled"] == int(positives > 0), "choice")
    require(len(probe.sent) == row["early"] and
            sum(i in probe.sent for i in chosen) == row["matched"], "individual preparation")
    groups[group].update({k: row[k] for k in KEYS[:9]})
    groups[group].update(used=len(chosen), misses=len(chosen)-row["matched"],
                         gain=2*row["matched"]-row["early"])


async def measure(desk, reader, data, db, models, mode, ticket):
    d, r = perf(desk), perf(reader)
    begin_arm = begin()
    groups = {k: Counter() for k in PARTS}
    total = Counter()
    for j, i, batch in data:
        t = begin()
        dispatch, model = resolve(mode, j, i, batch, models)
        port = Capture(desk, mode)
        routing = elapsed(t)
        ticket += 1
        row, chosen = await episode(port, reader, db, batch, approve(ticket),
                                    dispatch, model, "min", 0)
        row["policy"] += routing[0]
        row["policy_cpu"] += routing[1]
        if mode == "Q":
            require(not row["second"] and list(port.sent) == chosen, "precomputed minimum")
            row["extra"] = row.pop("stored")
            row["expanded"] = len(chosen)-row["extra"]
        require(not row["stored"], "no full retention")
        add(groups, port, chosen, row)
        total.update(row)
        total["max_refs"] = max(total["max_refs"], row["refs"])
        total["max_legs"] = max(total["max_legs"], row["legs"])
    total["wall"], total["host_cpu"] = elapsed(begin_arm)
    total["desk_cpu"], total["desk_bytes"] = diff(desk, d)
    total["reader_cpu"], total["reader_bytes"] = diff(reader, r)
    require(not set(total)-set(FIELDS), "measurement field")
    return ticket, [total[k] for k in FIELDS], {k: [v[m] for m in KEYS] for k, v in groups.items()}


async def replay(root):
    timer, initial = begin(), get_time()
    frozen = Path(__file__).parent.parent/"expand"/"training.json"
    models, info = train(root, approved=True)
    require(info["registered"] == json.loads(frozen.read_bytes())["registered"], "same training")
    phases = dict(rebuild=elapsed(timer))
    t = begin()
    stages, db = panel(root), schedule(root)
    phases["load"] = elapsed(t)
    rows, group = {}, {}
    with start("review", root, phases) as reader, launch(root, phases) as desk:
        t = begin()
        checks = guard(desk, reader, db)
        phases["checks"] = elapsed(t)
        ticket = 8
        for stage, batches in stages.items():
            for order in (0, 1):
                for mode in MODES[::1-2*order]:
                    ticket, row, report = await measure(desk, reader, batches, db, models, mode, ticket)
                    rows[f"{stage}_{order}_{mode}"] = row
                    require(group.setdefault(stage+"_"+mode, report) == report, "stable groups")
    phases["all"] = [*elapsed(timer), get_time()-initial]
    return dict(sdk=version("openai-agents"), columns=FIELDS, parts=KEYS, cells=group,
                checks=checks, timings=phases, results=rows)


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(replay(Path(sys.argv[1]))), separators=(",", ":")))
