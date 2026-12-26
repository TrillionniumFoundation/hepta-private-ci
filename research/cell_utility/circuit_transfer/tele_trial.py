"""New domain study. Freeze all partitions and groupings before scoring withheld episodes."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

import numpy as np

from grow import Trial, allocate, reassign
from grow_trial import SEEDS, average, dump
from teachers import HERE, NAMES, mean, metric, require
from tele_data import ACTIONS, TOPICS, TelePanel, TeleReplay, archive, partition

CORPUS = None
SPLITS = tuple((t, k) for t in TOPICS for k in NAMES)


def init(data):
    global CORPUS
    CORPUS = data


def direct(replay, w):
    require(w.shape == (65, len(ACTIONS)) and w.dtype == np.int64
            and abs(w).max() <= 24*8*(1 << 24), "student")
    pred = (replay.x@w).argmax(1)
    return dict(full=mean(metric(replay.study, replay.rows, pred)),
                tools=mean(metric(replay.study, replay.rows, pred, tools=True)),
                hits=int((pred == replay.y).sum()))


def task(topic, target, lock=None):
    study = partition(CORPUS, topic)
    wanted = tuple(name for name in NAMES if name != target)
    leaves = tuple(u for k in wanted for u in allocate(study, k))
    trial = Trial(tuple(n for n in wanted for _ in range(8)), leaves,
                  {name: TelePanel(study, name) for name in wanted})
    points = [trial.grow(seed) for seed in SEEDS]
    raw = dict(topic=topic, target=target, sources=wanted, parts=list(map(len, study.blocks)),
               counts=[len(v.samples) for v in leaves], split=sha256(dump(study.blocks)).hexdigest(),
               traces=[v[1] for v in points])
    if lock is None:
        return raw
    require(dump(raw) == dump(lock), "training or split changed")
    replay = TeleReplay(study, CORPUS[2], target)
    controls = {k: direct(replay, points[0][0][k][0]) for k in ("local", "source", "pool")}
    controls["reply"] = direct(replay, np.zeros((65, len(ACTIONS)), np.int64))
    values = {"selected": [], "random": []}
    for j, (models, trace) in enumerate(points):
        for k in values:
            for r, head in enumerate(models[k]):
                assembly = trace["parts"] if k == "selected" else reassign(trace["parts"], j, r)
                moves = replay.group([trial.head(g) for g in assembly], list(map(len, assembly)))
                check = direct(replay, head)
                require(all(check[v] == moves["fixed_sum_"+v] for v in check), "single student")
                values[k].append(moves)
    groups = {k: average(v) for k, v in values.items()}
    require(len(values["selected"]) == 4 and len(values["random"]) == 48, "seed controls")
    row, random = groups["selected"], groups["random"]
    at = row["track_vote_full"]
    simple = row["fixed_sum_full"]
    flags = dict(single_random=simple > random["fixed_sum_full"], single_pool=simple > controls["pool"]["full"],
                 vote_random=at > random["track_vote_full"], vote_pool=at > controls["pool"]["full"],
                 vote_static=at > row["fixed_vote_full"])
    flags["primary"] = flags["single_pool"] and flags["single_random"]
    flags["secondary"] = all(v for k, v in flags.items() if k.startswith("vote_"))
    require(row["verified"] == len(replay.bounds) and row["positions"] == len(replay.rows), "scope")
    return dict(controls=controls, **groups, flags=flags, episodes=len(replay.bounds),
                n=len(replay.rows), tools=int((replay.y != 0).sum()),
                outside=int((replay.y == len(ACTIONS)).sum()))


def process(pool, frozen=None):
    jobs = {}
    for t, k in SPLITS:
        name = t+"_"+k
        jobs[name] = pool.submit(task, t, k, None if frozen is None else frozen[name])
    return {k: v.result() for k, v in jobs.items()}


def finish(result, source, lock):
    targets = list(result.values())
    rates = {k: average([v[k] for v in targets]) for k in ("selected", "random")}
    rates.update({k: average([v["controls"][k] for v in targets]) for k in ("local", "pool", "source", "reply")})
    counts = {k: sum(v[k] for v in targets) for k in ("n", "tools", "episodes", "outside")}
    for k in ("episodes", "outside", "rows"):
        require(counts[k if k != "rows" else "n"] == sum(v[k] for v in source.values()), "coverage")
    wins = {k: sum(row["flags"][k] for row in targets) for k in targets[0]["flags"]}
    gates = {k: wins[k] == len(targets) for k in ("primary", "secondary")}
    return dict(means=rates, counts=counts, wins=wins, gates=gates, lock=sha256(lock).hexdigest(),
                results=result)


def run(folder, lock, output=None):
    data = archive(folder)
    files = ("TELE_PLAN.md", "TELE_SCOPE.md", "tele_data.py", "tele_trial.py", "tele_sources.json",
             "grow.py", "grow_trial.py", "teachers.py", "track.py", "../prefix.py", "../moments.py")
    bound = {k: sha256((HERE/k).read_bytes()).hexdigest() for k in files}
    with ProcessPoolExecutor(max_workers=4, initializer=init, initargs=(data,),
                             mp_context=multiprocessing.get_context("fork")) as pool:
        all_records = process(pool)
        receipt = dump(dict(files=bound, cohort=data[-1], assignments=all_records))
        if output is None:
            with lock.open("xb") as f:
                f.write(receipt)
            return
        require(receipt == lock.read_bytes(), "changed holdout design")
        score = finish(process(pool, all_records), data[-1], receipt)
    with output.open("xb") as f:
        f.write(dump(score))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
