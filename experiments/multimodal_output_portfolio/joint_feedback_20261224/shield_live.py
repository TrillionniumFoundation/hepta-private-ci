"""Independent HIA repricing of the protected and rounded dynamic schedules."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
from pathlib import Path
import os
import sys
import numpy as np
import torch
from av_data import digest, identity, dump
from filtered_data import BODIES
from filtered_eval import table, compare, summaries
import filtered_live as live
from resource_opt import require
from shield_round import sources as locked
from verify_ewt import read


def sources(stage):
    return locked() | live.manifest(stage) | {k: digest(k) for k in ("shield-round.json", "shield_live.py",
                               "filtered_eval.py", f"filtered-{stage}-live.json")}


def run(root, stage, image):
    torch.set_num_threads(1)
    manifest = sources(stage)
    base = read("shield-round.json")
    require(base["sources"] == locked(), "plan records")
    models = {}
    for b in BODIES:
        r = base["models"][b]
        require(r["upper"] < 0. and max(r["result"]["constraints"]) <= 0., "protection")
        models[b] = {"protected": dict(**r["plan"], kind="risk")}
    # A separate output label avoids replacing any of the old paid traces.
    live.ROOT, live.STAGE, live.IMAGE = root, "shield-"+stage, image
    live.FIT, live.DESIGN, live.PLANS = live.parameters(), live.design(), models
    live.DATA = live.load(root, stage)
    with ProcessPoolExecutor(3, mp_context=mp.get_context("fork")) as jobs:
        logs = dict(jobs.map(live.work, BODIES))
    book, ids, p = table(root, stage)
    for b in BODIES:
        with np.load(root/"structured"/f"orders-shield-{stage}-{b}.npz", allow_pickle=False) as z:
            pack = {k: z[k] for k in z.files if k != "fingerprint"}
            require(identity(pack) == str(z["fingerprint"]) == logs[b]["arrays"] and
                    np.array_equal(pack["ids"], ids) and np.array_equal(pack["preference"], p), "common law")
        book[b+"_protected"] = pack["protected"]
    people, scores = {}, {}
    for name, x in book.items():
        scores[name], people[name] = summaries(x, ids, p)
    paired = {}
    for b in BODIES:
        candidate = b+"_protected"
        rivals = [b+"_"+k for k in ("shared", "initial", "adaptive", "neutral")]
        rivals.extend(v+"_protected" for v in BODIES if b != v)
        paired[b] = {ref: compare(candidate, ref, scores, people, book, ids) for ref in rivals}
        v = paired[b][b+"_shared"]
        delta = book[candidate][:, 6]-book[b+"_shared"][:, 6]
        worst = max(delta[ids == i].mean() for i in np.unique(ids))
        v["worst_speaker_loss"] = float(worst)
        stress = v["stress"]["recording"]
        head = [stress[k]["stress"] for k in ("text", "image", "energy", "motion")]
        if stage == "dev":
            oracle = base["models"][b]["result"]
            require(abs(stress["bounded"]["stress"]-oracle["criterion"]) < 1.e-11 and
                    abs(np.array(head)-oracle["constraints"][:4]).max() < 1.e-11 and
                    abs(worst-max(oracle["constraints"][4:])) < 1.e-11, "independent protection")
            require(max(head) <= 0. and worst <= 0., "actual protection")
        print(b, scores[candidate]["ce"], v["paired"]["ce"], worst, head)
    require(sources(stage) == manifest, "executable revision")
    return dict(stage=stage, n=len(p), people=len(np.unique(ids)), booked=logs, pairs=paired, sources=manifest,
                models={b: scores[b+"_protected"] for b in BODIES})


if __name__ == "__main__":
    os.umask(0o077)
    stage, path = sys.argv[1:]
    require(stage in ("dev", "test"), "phase")
    dump(Path(f"shield-{stage}-live.json"), run(Path(os.environ["GRID_ROOT"]), stage, Path(path)))
