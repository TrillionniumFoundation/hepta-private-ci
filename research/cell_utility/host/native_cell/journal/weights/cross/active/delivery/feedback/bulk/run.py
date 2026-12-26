"""Two isolated repeats of the same public finite service experiment."""
import asyncio
from collections import Counter, defaultdict
from contextlib import closing, contextmanager, ExitStack
from importlib.metadata import version
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host import Controller
from host.native_cell.exercise import offline
from stream_owner import require
from ..policy import MASKS, WORLDS, questions
from ..rebind.incremental import Incremental
from ..rebind.port import Group, Worker
from ..rebind.run import perform, audit, summary
from .current import Timed


class Single(Group):
    def __init__(self, binary):
        self.jobs = [Worker(binary, "bind")]
        self.generation = None
        self.outputs = []

    def order(self):
        return self.jobs

    def read(self, owner, current, x, meter):
        t = clock()
        owner.check(current)
        meter["host"]["approval"].update(read_ns=clock()-t)
        q = self.jobs[0].read(current.bundle, x, meter["bind"])
        t = clock()
        owner.check(current)
        meter["host"]["approval"].update(read_ns=clock()-t, read=1)
        self.outputs.append((x, q))
        return int(q >= 0)


@contextmanager
def single(binary, meter):
    group = Single(binary)
    try:
        yield group
    finally:
        group.stop(meter)


class Builder:
    def __init__(self):
        self.incremental = Incremental()

    def compile(self, owner, group, measurements, *, withdrawal=False):
        if withdrawal:
            self.incremental.clear()
        flags = Counter()
        t = clock()
        snap = self.incremental.build(owner, flags)
        elapsed = clock()-t
        if withdrawal:
            require(flags["full"] == 1, "withdrawal rebuild")
        if group.generation is None:
            kind = "first"
        else:
            old = group.jobs[0].held
            require(old is not None, "permitted numerical comparison")
            kind = "same" if old == snap.bundle.weights else "changed"
        measurements["host"][kind].update(**flags, n=1, compile_ns=elapsed)
        group.bind(owner, snap, measurements, kind)
        return snap, kind


@contextmanager
def opened(directory, worker, binary, method):
    with closing(Controller(directory/"service.sqlite", "airline", create=True)) as host:
        yield Timed(host, worker, binary, method, approved=True)


def add(target, values):
    for key, value in values.items():
        if isinstance(value, dict):
            add(target.setdefault(key, {}), value)
        else:
            target[key] = target.get(key, 0)+value


async def replay(tmp, paths, method, env, warm, i):
    scores = {name: summary() for name in ("ordinary", "reserve")}
    matched = {}
    t = clock()
    with ExitStack() as stack:
        pair = {}
        for spare in ((False, True) if i % 2 == 0 else (True, False)):
            name = "reserve" if spare else "ordinary"
            folder = Path(stack.enter_context(TemporaryDirectory(dir=tmp)))
            owner = stack.enter_context(opened(folder, *paths, method))
            group = stack.enter_context(single(paths[1], scores[name]["shutdown"]))
            pair[name] = await perform(owner, group, Builder(), env, warm, spare, scores[name])
        await audit(env, pair, scores)
        for name, item in pair.items():
            scores[name]["valid"] = item.owner.elapsed
            matched[name] = (item.support, item.decisions, item.workers.outputs)
    return scores, matched, clock()-t


def totals(scores, wall):
    result = Counter(wall=wall)
    for r in scores.values():
        actual = r["service"]
        result.update(service=actual["paired_ns"], sdk=actual["sdk_ns"],
                      teaching=actual["lesson_ns"], calls=r["valid"]["transactions"]["ns"],
                      verify=sum(t["ns"] for k, t in r["valid"].items() if k != "transactions"))
    return result


def paired(records):
    result = {}
    for k in records[0]["row"]:
        d = [item["row"][k]-item["join"][k] for item in records]
        result[k] = dict(row_minus_join_ns=sum(d), count=len(d), positive=sum(v > 0 for v in d),
                         min_ns=min(d), max_ns=max(d), median_ns=median(d))
    return result


async def execute(tmp, paths):
    scores, pairs = {}, {}
    for warm, key in ((False, "cold_start"), (True, "prior")):
        out = scores[key] = {k: {} for k in ("row", "join")}
        times = []
        for i, env in enumerate(w for w in WORLDS if w[0] in MASKS[::5]):
            checks, elapsed = {}, {}
            for method in (("row", "join") if i % 2 == 0 else ("join", "row")):
                obs, checks[method], wall = await replay(tmp, paths, method, env, warm, i)
                add(out[method], obs)
                elapsed[method] = totals(obs, wall)
            require(checks["row"] == checks["join"], "different SDK or native decisions")
            times.append(elapsed)
        pairs[key] = {"all": paired(times), "row_first": paired(times[::2]),
                      "join_first": paired(times[1::2])}
        for method in out:
            out[method]["wall_ns"] = sum(t[method]["wall"] for t in times)
    return scores, pairs


def run(*args):
    require(version("openai-agents") == "0.28.0", "SDK")
    paths = tuple(Path(a) for a in args)
    start = clock()
    with TemporaryDirectory() as tmp, offline():
        questions()
        prep_ns = clock()-start
        scores, pairs = asyncio.run(execute(tmp, paths))
    return dict(elapsed_ns=clock()-start, solve_ns=prep_ns, scores=scores, pairs=pairs)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
