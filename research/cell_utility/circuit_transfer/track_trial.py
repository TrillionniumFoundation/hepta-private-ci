"""Run all registered routes for every frozen grouping, including the random controls."""
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as Q
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys

from grow import Panel, Trial, allocate, reassign
from grow_trial import DOMAINS, SEEDS, average, dump
from loss_trial import LOCK
from teachers import HERE, NAMES, load, prepare, require
from track import Replay


def fold(folder, domain, target, prior, reference, pool_score):
    study = prepare(folder, domain)
    names = tuple(t for t in NAMES if t != target)
    trial = Trial(tuple(t for t in names for _ in range(8)),
                  tuple(v for name in names for v in allocate(study, name)),
                  {t: Panel(study, t, 1) for t in names})
    replay = Replay(study, load(folder, domain, target)[1], target)
    def measure(parts):
        # Stable minimum leaf breaks ties between equal posterior weights.
        require(tuple(sorted(parts)) == parts, "leaf order")
        return replay.measure([trial.head(g) for g in parts], list(map(len, parts)))
    groups = {"selected": [], "random": []}
    for seed, trace in zip(SEEDS, prior["runs"], strict=True):
        _, lock = trial.grow(seed)
        require(dump(lock) == dump(trace), "group trace")
        parts = lock["parts"]
        groups["selected"].append(measure(parts))
        groups["random"].extend(measure(reassign(parts, seed, j)) for j in range(12))
    out = {}
    for key, values in groups.items():
        rec = average(values)
        require(rec["verified"] == rec["episodes"] == len(replay.bounds), "bound coverage")
        for tag, old in (("fixed_sum", "student"), ("fixed_vote", "vote")):
            for suffix, orig in (("_full", "held_"), ("_tools", "tool_")):
                require(rec[tag+suffix] == Q(reference[key][orig+old]), "static reference")
        out[key] = rec
    vote = out["selected"]["track_vote_full"]
    out.update(above_static=vote > out["selected"]["fixed_vote_full"],
               above_random=vote > out["random"]["track_vote_full"], above_pool=vote > Q(pool_score))
    return out


def run(folder):
    raw = (HERE/"grow_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == LOCK, "lock")
    lock = json.loads(raw)
    for pname, h in lock["files"].items():
        require(sha256((HERE/pname).read_bytes()).hexdigest() == h, pname)
    score = json.loads((HERE/"grow_score.json").read_bytes())
    loss = json.loads((HERE/"loss_score.json").read_bytes())
    require(sha256((HERE/"grow_score.json").read_bytes()).hexdigest() == loss["files"]["grow_score.json"]
            and score["lock"] == loss["files"]["grow_lock.json"] == LOCK, "reference")
    with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as workers:
        jobs = {}
        for domain in DOMAINS:
            for name in NAMES:
                k = domain+"_"+name
                saved = (HERE/("grow_"+k+".json")).read_bytes()
                require(sha256(saved).hexdigest() == lock["records"][k], "record")
                pool = score["folds"][k]["scores"]["fixed_8"]["pool"]["full"]
                jobs[k] = workers.submit(fold, folder, domain, name, json.loads(saved)["fixed_8"],
                                         loss["folds"][k], pool)
        rows = {k: j.result() for k, j in jobs.items()}
    keys = ("above_static", "above_random", "above_pool")
    better = {k: sum(v[k] for v in rows.values()) for k in keys}
    better["all"] = sum(all(v[k] for k in keys) for v in rows.values())
    means = {k: average([v[k] for v in rows.values()]) for k in ("selected", "random")}
    coverage = sum(r["selected"]["verified"]*4+r["random"]["verified"]*48 for r in rows.values())
    files = ("track.py", "track_trial.py", "TRACK_PLAN.md", "loss_trial.py", "loss_score.json",
             "grow_score.json", "grow_lock.json")
    return dict(means=means, folds=rows, wins=better, bounds=coverage,
                inputs={k: sha256((HERE/k).read_bytes()).hexdigest() for k in files})


if __name__ == "__main__":
    raw = dump(run(Path(sys.argv[1])))
    with Path(sys.argv[2]).open("xb") as f:
        f.write(raw)
