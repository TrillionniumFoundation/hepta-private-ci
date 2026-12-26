"""Freeze the complete training trace before any target is scored in this experiment."""
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as Q
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

from grow import Panel, Trial, allocate, split, digest
from teachers import HERE, NAMES, prepare, require

SIZES = (1, 2, 4, 8)
TRACKS = ("fixed", "more")
SEEDS = range(4)
DOMAINS = ("airline", "retail")
METHODS = ("selected", "local", "source", "pool", "random")


def dump(data):
    return (json.dumps(data, default=str, sort_keys=True, separators=(",", ":"))+"\n").encode()


def average(values):
    return {k: sum((v[k] for v in values), Q())/len(values) for k in values[0]}


def summarize(traces, target):
    metrics = {key: [] for key in METHODS}
    for bundle in traces:
        for key, heads in bundle.items():
            values = [target.score(h, detailed=True) for h in heads]
            metrics[key].append(average(values))
    result = {k: average(vs) for k, vs in metrics.items()}
    require(all(v["positions"] == len(target.y) for v in result.values()), "duplicated denominator")
    return result


def index(track, s):
    return ("fixed" if s == 8 else track)+"_"+str(s)


def task(folder, domain, held, frozen=None):
    study = prepare(folder, domain)
    sources = tuple(i for i in NAMES if i != held)
    samples = {name: allocate(study, name) for name in sources}
    panels = {name: Panel(study, name, 1) for name in sources}
    report, models, pooled, per_teacher = {}, {}, set(), set()
    terminal = None
    for track in TRACKS:
        for s in SIZES:
            name = index(track, s)
            origin = tuple(k for k in sources for _ in range(s))
            leaves = tuple(x for k in sources for x in split(samples[k], s, track))
            parts = [len(v.samples) for v in leaves]
            if name in report:
                require(s == 8 and track == "more" and all(x is y for x, y in zip(leaves, terminal, strict=True)),
                        "endpoint identity")
                continue
            if s == 8:
                terminal = leaves
            trace = Trial(origin, leaves, panels)
            bundles, runs = zip(*(trace.grow(seed) for seed in SEEDS))
            models[name] = bundles
            report[name] = dict(counts=parts, runs=runs, sources=sources)
            if track == "fixed":
                pooled.add(digest([bundles[0]["pool"][0]//s]))
                per_teacher.add(digest([bundles[0]["source"][0]//s]))
    require(len(pooled) == len(per_teacher) == 1, "budget invariant")
    if frozen is None:
        return report
    require(dump(report) == dump(frozen), "changed proposals")
    panel = Panel(study, held, 2)
    result = {name: summarize(bundles, panel) for name, bundles in models.items()}
    wins = {k: result["fixed_8"]["selected"]["full"] > result["fixed_8"][k]["full"]
            for k in METHODS if k != "selected"}
    monotone = {}
    for track in TRACKS:
        curve = [result[index(track, s)]["selected"]["full"] for s in SIZES]
        monotone[track] = all(a <= b for a, b in zip(curve, curve[1:]))
    return dict(scores=result, wins=wins, monotone=monotone)


def run(folder, lock_dir, output=None):
    files = ("GROW_PLAN.md", "grow.py", "grow_trial.py", "teachers.py", "sources.json",
             "../prefix.py", "../moments.py", "../overlap.py")
    bound = {p: sha256((HERE/p).read_bytes()).hexdigest() for p in files}
    roster = {d+"_"+n: (d, n) for d in DOMAINS for n in NAMES}
    paths = {k: lock_dir/("grow_"+k+".json") for k in roster}
    frozen = {k: None for k in roster}
    manifest = lock_dir/"grow_lock.json"
    if output:
        index_data = json.loads(manifest.read_bytes())
        require(index_data["files"] == bound and set(index_data["records"]) == set(roster), "source drift")
        for name, path in paths.items():
            raw = path.read_bytes()
            require(sha256(raw).hexdigest() == index_data["records"][name], "trace drift")
            frozen[name] = json.loads(raw)
    with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
        work = {k: pool.submit(task, folder, *args, frozen[k]) for k, args in roster.items()}
        rows = {k: v.result() for k, v in work.items()}
    if not output:
        records = {}
        for k, path in paths.items():
            raw = dump(rows[k])
            with path.open("xb") as f:
                f.write(raw)
            records[k] = sha256(raw).hexdigest()
        with manifest.open("xb") as f:
            f.write(dump(dict(files=bound, records=records)))
        return
    better = sum(all(r["wins"].values()) for r in rows.values())
    growing = {k: sum(v["monotone"][k] for v in rows.values()) for k in TRACKS}
    with output.open("xb") as f:
        f.write(dump(dict(folds=rows, all_controls=better, monotone=growing,
                          lock=sha256(manifest.read_bytes()).hexdigest())))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
