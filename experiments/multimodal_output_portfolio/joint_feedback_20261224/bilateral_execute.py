"""Prospective controller replay: the producer never receives the evaluator's later observations."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import numpy as np
import torch
from audience_data import read
from audience_live import decode_text
from av_data import digest, dump
from bilateral import tasks
from bilateral_eval import decisions
from bilateral_live import Runtime, lock
from bilateral_stop import locked, groups, inputs
from exit_live import sample
from exit_tree import propose
from joint_dates import SEEDS
from native_debit import ELF
from resource_opt import require


def act(name):
    global SERVER
    if SERVER is None:
        SERVER = Runtime(ROOT, IMAGE, BOOK)
    server = SERVER
    offer = decisions(FIT[name])
    stats = dict(calls=0, rows=0, steps=0, read=0, content=0., changed=0, deliveries=[0]*4)
    values = {key: dict(saved=0., seconds=0.) for key in offer}
    for j, seed in enumerate(SEEDS):
        key = name+"_"+str(seed)
        server.fetch(key, dict(tasks())[key])
        path = ROOT/"bilateral"/("outer-"+key+".npz")
        require(digest(path) == RECEIPT[key]["trace"], "previously paid")
        with np.load(path, allow_pickle=False) as z:
            target, receipt = z["out"], z["receipts"]
        menu = sorted({k for v in offer.values() for k, _ in v[j]})
        intended = {k: propose(PANEL["dist"], k) for k in menu}
        times = {k: 0. for k in menu}
        rng = np.random.default_rng(125812+j)
        for t in range(4):
            for pos in range(0, len(X), 96):
                ix = slice(pos, min(len(X), pos+96))
                for k in rng.permutation(menu).tolist():
                    before = server.calls
                    out, final, paid, ns = sample(server, key, X[ix], t, k)
                    times[k] += ns*1.e-9
                    mask = np.arange(4) <= final[:, None]
                    expected = np.minimum(intended[k][ix], t)
                    require(np.array_equal(final, expected) and (paid[~mask] == -1).all()
                            and np.array_equal(paid[mask], receipt[ix][mask])
                            and server.calls-before == int(mask.sum())*4, "stop and debit")
                    ref = target[ix][np.arange(len(out)), final]
                    stats["calls"] += server.calls-before
                    stats["rows"] += len(out)
                    stats["steps"] += int(mask.sum())
                    stats["read"] += int(np.array([4, 5, 6, 8])[final].sum())
                    stats["deliveries"] = (np.array(stats["deliveries"])+np.bincount(final, minlength=4)).tolist()
                    stats["content"] = max(stats["content"], float(abs(out-ref).max()))
                    stats["changed"] += int((decode_text(out) != decode_text(ref)).sum())
        for tag, seq in offer.items():
            for k, p in seq[j]:
                values[tag]["seconds"] += times[k]*p
                values[tag]["saved"] += p*float(LAW.w @ np.array([1.5, .75, .25, 0.])[intended[k]])/3.
    for tag, v in values.items():
        require(abs(v["saved"]-REPORT[name][tag]["saved"]) < 1.e-10, "observations")
    require(stats["content"] < 1.e-10 and stats["changed"] == 0, "frozen action")
    print(name, stats["rows"], stats["calls"], flush=True)
    return name, dict(**stats, methods=values)


def run(root, image):
    global LAW, PANEL, RECEIPT, REPORT, FIT, BOOK, ROOT, IMAGE, X, SERVER
    ROOT, IMAGE, SERVER = root, image, None
    torch.set_num_threads(1)
    FIT, BOOK = locked(), lock()
    LAW, PANEL, RECEIPT = inputs(root, "outer")
    X = read(root, "outer")["x"]
    prior = json.loads(Path("bilateral-results.json").read_bytes())
    require(all(digest(k) == v for k, v in prior["sources"].items()), "evaluation")
    REPORT = prior["models"]
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        table = dict(pool.map(act, groups()))
    return dict(models=table, elf=ELF, calls=sum(v["calls"] for v in table.values()),
                rows=sum(v["rows"] for v in table.values()), sources={k: digest(k) for k in (
                "bilateral-results.json", "bilateral_live.py", "bilateral_execute.py", "exit_live.py",
                "native_debit.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("bilateral-execute.json"), run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1])))
