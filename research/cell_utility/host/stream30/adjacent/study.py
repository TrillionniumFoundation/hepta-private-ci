"""Replay every lookup and preserve the historical stage boundary, including its last bid."""
import asyncio
from collections import Counter, defaultdict
from dataclasses import astuple
from importlib.metadata import version
import json
from pathlib import Path
import sys
from time import perf_counter_ns as now

from stream_owner import require
from ..connection.public import schedule
from ..connection.model import begin, elapsed
from ..connection.study import perf, diff, get_time
from ..reuse.runner import run_batch
from ..reuse.service import Scope
from ..trial import offline
from .model import ARMS, LEARNERS, candidates, decide, teach
from .worker import launch

FIELDS = ("runners calls empty scans prior lookup_cpu rpc verify_cpu sdk sdk_cpu settle "
          "proposals taken waste positions wanted available misses late early early_taken "
          "prep prep_cpu prep_check prep_check_cpu decision decision_cpu "
          "edge idle gap dispatch completion query arrival visible "
          "host_cpu desk_cpu timer_cpu wall desk_bytes timer_bytes").split()
GROUP = ("batches candidates wanted possible issued taken waste gain").split()


class Recorder:
    def __init__(self, desk, scope):
        self.desk, self.scope = desk, scope
        self.empty, self.bill = None, None
        self.delivered = self.ready = 0

    def call(self, verb, *args):
        if verb == "close":
            return self.desk.call("release", astuple(self.scope))
        if verb != "read":
            return self.desk.call(verb, *args)
        data, counts, self.bill, self.ready = self.desk.call(verb, *args)
        self.delivered = now()
        self.empty = [v == "[]" for v in data]
        return data, counts


def add_preparation(out, bill, decision, due, take):
    ready, work, use, check, verify = bill
    if ready:
        require(decision <= ready <= now(), "bounded preparation")
        out.update(early=int(ready <= due), early_taken=int(take and ready <= due),
                   prep=work, prep_cpu=use, prep_check=check, prep_check_cpu=verify)


def summarize(scenarios, out):
    cells = defaultdict(Counter)
    contests = [defaultdict(Counter) for _ in range(3)]
    for flags, actual, pos, router in scenarios:
        m, r = len(flags), len(actual)
        key = str(min(2, m)) + str(min(2, r))
        take = int(pos in actual)
        cells[key].update(batches=1, candidates=m, wanted=r, possible=int(r > 0),
                          issued=int(pos is not None), taken=take,
                          waste=int(pos is not None)-take, gain=2*take-int(pos is not None))
        if m:
            # The frozen teaching table can depend on the target assistant (H),
            # or the assistant and its task (U/X). Do not cap them by a pooled rule.
            for level, lookup in enumerate(contests):
                freq = lookup[flags, router[:level]]
                freq["n"] += 1
                freq.update(actual)
    require(sum(c["batches"] for c in cells.values()) == out["runners"], "batches paired")
    require(sum(c["taken"] for c in cells.values()) == out["prior"], "redemption")
    out.update(taken=out["prior"], waste=out["proposals"]-out["prior"],
               positions=sum(c["candidates"] for c in cells.values()),
               wanted=sum(c["wanted"] for c in cells.values()),
               available=sum(c["possible"] for c in cells.values()))
    out.update(misses=out["available"]-out["taken"])
    upper = [sum(max([0]+[2*freq[i]-freq["n"] for i in range(len(flags))])
                 for (flags, _), freq in lookup.items()) for lookup in contests]
    require(out["scans"] == out["calls"]-out["taken"] and
            out["taken"] <= out["available"] <= out["wanted"], "work equation")
    return {key: [cells[key][k] for k in GROUP] for key in ("00", "10", "11", "20", "21", "22")}, upper


async def stage(desk, timer, db, models, label, index, epoch, pause, mode, out, scenarios):
    # Only the timer process owns the length and future of this historical stage.
    j, i, batch = timer.call("begin", label, index)
    model = models.get((mode, j, i))
    require((mode in LEARNERS) == (model is not None), "teaching availability")
    scope = Scope(epoch, 1, epoch, "full", "one", True, False, True, True)
    stamp = astuple(scope)
    require(desk.call("open", stamp) is True, "new approval")
    seq, due, issued, decision = 0, 0, 0, 0
    prior, hit, seen = None, False, 0
    while True:
        batch = tuple(map(tuple, batch))
        require(len(set(batch)) == len(batch), "no duplicate positions in these archives")
        seq += 1
        wire = Recorder(desk, scope)
        start = now()
        row = await run_batch(wire, scope, seq, batch, db)
        origin = now()
        require(row["prior"] == int(hit) and wire.ready <= wire.delivered <= origin,
                "exact next-batch substitution")
        if prior is not None:
            require(due <= seen <= start <= wire.ready and
                    (wire.bill[0] != 0) == (prior is not False), "offer before next read")
            if hit:
                require(wire.bill[0] <= wire.ready, "computed before use")
            add_preparation(out, wire.bill, decision, due, hit)
            out.update(edge=1, dispatch=start-seen, completion=origin-due,
                       query=wire.ready-due, arrival=wire.delivered-due)
        for field in ("runners", "calls", "empty", "scans", "prior", "lookup_cpu", "rpc",
                      "verify_cpu", "sdk", "sdk_cpu", "settle"):
            out[field] += row[field]

        due = origin+pause
        timer.put("reveal", due)
        t = begin()
        choices = candidates(batch)
        flags = tuple(wire.empty[slot] for _, slot in choices)
        pos = decide(mode, flags, model)
        decision = now()
        if pos is not None:
            desk.put("prepare", stamp, seq, pos, True)
        issued = now()
        cost = elapsed(t)
        # Do not poll, read or pass the suffix before committing this decision.
        opened, following = timer.get()
        seen = now()
        require(origin <= decision <= issued <= seen and due <= opened <= seen, "clock order")
        keys = set(map(tuple, following or ()))
        wanted = {k for k, (key, _) in enumerate(choices) if key in keys}
        hit = pos in wanted
        scenarios.append((flags, wanted, pos, (j, i)))
        out.update(proposals=int(pos is not None), late=int(pos is not None and issued > due),
                   decision=cost[0], decision_cpu=cost[1], gap=opened-due, visible=seen-due)
        if following is None:
            bill = desk.call("release", stamp)
            require(bool(bill[0]) == (pos is not None) and not hit, "abandoned preparation")
            add_preparation(out, bill, decision, due, False)
            out.update(idle=1)
            return
        prior, batch = (pos is not None), following


async def replay(root):
    init, child = begin(), get_time()
    frozen = json.loads(Path(__file__).with_name("training.json").read_bytes())
    models, trained = teach(root, authorized=True)
    require(frozen["registered"] == trained["registered"], "teaching lock")
    times = dict(rebuild=elapsed(init))
    t = begin()
    db = schedule(root)
    times["load"] = elapsed(t)
    rows, partitions, oracle, epoch = {}, {}, {}, 0
    with launch("timer", root, times) as (timer, volumes), launch("desk", root, times) as (desk, _):
        for label in ("first", "repeat"):
            for gap in (2, 0):
                for order in (0, 1):
                    for mode in ARMS[::1-2*order]:
                        key = f"{label}_{gap}_{order}_{mode}"
                        t0, t1 = perf(timer), perf(desk)
                        t, totals, examples = begin(), Counter(), []
                        for i in range(volumes[label][2]):
                            epoch += 1
                            await stage(desk, timer, db, models, label, i, epoch, gap*1_000_000,
                                        mode, totals, examples)
                        totals["wall"], totals["host_cpu"] = elapsed(t)
                        totals["desk_cpu"], totals["desk_bytes"] = diff(desk, t1)
                        totals["timer_cpu"], totals["timer_bytes"] = diff(timer, t0)
                        groups, ceiling = summarize(examples, totals)
                        require(groups == partitions.setdefault(label+"_"+mode, groups) and
                                ceiling == oracle.setdefault(label, ceiling), "fixed decisions")
                        require(not set(totals)-set(FIELDS) and
                                [totals[k] for k in ("idle", "runners", "calls")] == volumes[label][2:]
                                and totals["edge"]+totals["idle"] == totals["runners"], "full denominator")
                        rows[key] = [totals[f] for f in FIELDS]
    times["all"] = [*elapsed(init), get_time()-child]
    return dict(sdk=version("openai-agents"), volumes=volumes, columns=FIELDS, group=GROUP,
                cells=partitions, oracle=oracle, timings=times, results=rows)


if __name__ == "__main__":
    with offline():
        print(json.dumps(asyncio.run(replay(Path(sys.argv[1]))), separators=(",", ":")))
