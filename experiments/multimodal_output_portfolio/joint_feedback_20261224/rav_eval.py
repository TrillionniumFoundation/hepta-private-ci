"""Apply source-trained policies without adapting to external speakers, frames or labels."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
import torch
from audience_bank import propose as propose_content, history, read_meta
from audience_data import read
from audience_live import decode_text
from audience_utility import SPANS
from av_data import digest, dump, identity, weights
from bank_eval import sign_p
from bilateral import tasks
from bilateral_eval import contrasts
from bilateral_live import Runtime, lock
from bilateral_stop import groups, locked
from debit import UNIT, reserve, PRICES
from exit_live import sample
from exit_tree import propose
from joint_dates import SEEDS
from joint_dates_check import replay
from native_debit import ELF
from rav_metric import measure, evaluate
from rav_reader import load, OFFSETS, MANIFEST, release
from resource_opt import require


def lookup_baselines(engine, x, h, target):
    """Copy the last observed measurements or use the fitted lookup, under the same feedback plan."""
    n = len(x)
    key = "lookup_forward_feedback"
    engine.fixed[key] = ("lookup", "forward", "feedback")
    out, bill = replay(engine, key, x, 3)
    amount = bill[:, :, :4]
    raw = x[:, [3, 4, 5, 7]]
    copy = np.broadcast_to(engine.prior, (n, 4, 378)).copy()
    for j, source in enumerate((raw[:, :, 27:91], np.tile(raw[:, :, 91:95], (1, 1, 4)),
                                np.tile(raw[:, :, 95:111], (1, 1, 4))), 1):
        l, r = SPANS[j]
        copy[:, :, l:r-6] += np.cumsum((source-engine.prior[l:r-6])*(amount[:, :, j:j+1]/UNIT), 1)
    # The copy baseline pays for the same four channels even though it has no language update.
    for i in range(n):
        hold = (0,)*4
        cash = 15*UNIT
        for qty in amount[i].tolist():
            hold, cash = reserve(engine.debit, hold, qty, cash)
    base, unpaid = replay(engine, "hold", x, 3)
    return {"prior": (measure(base, unpaid, target, engine.scale), np.zeros(n, int)),
            "last": (measure(copy, bill, target, engine.scale), np.full(n, 3, int)),
            "table": (measure(out, bill, target, engine.scale), np.full(n, 3, int))}


def control(t):
    x, y, ids, h, w = PANELS[t]
    engine = Runtime(ROOT, IMAGE, BOOK)
    menu = lookup_baselines(engine, x, h, y)
    values = {k: evaluate(h, w, ids, [sample], end)[0] for k, (sample, end) in menu.items()}
    return dict(values=values, calls=engine.calls, people=len(np.unique(ids)), n=len(x))


def score(job):
    global SERVER
    t, name = job
    if SERVER is None:
        SERVER = Runtime(ROOT, IMAGE, BOOK)
    x, target, ids, h, w = PANELS[t]
    server = SERVER
    plans = FIT[name]["tree"]["support"]
    require(len(plans) == 1 and plans[0][1] == 1., "source selected a pure rule")
    k = plans[0][0]
    intended = propose(h, k)
    runs = []
    count = server.calls
    steps, delivered, err, changed = 0, 0, 0., 0
    for seed in SEEDS:
        key = f"{name}_{seed}"
        server.fetch(key, dict(tasks())[key])
        records = [replay(server, key, x[i:i+96], 3) for i in range(0, len(x), 96)]
        out, receipts = (np.concatenate(a) for a in zip(*records))
        runs.append(measure(out, receipts, target, server.scale))
        for end in range(4):
            for start in range(0, len(x), 96):
                ix = slice(start, min(len(x), start+96))
                state, last, ledger, _ = sample(server, key, x[ix], end, k)
                actual = np.minimum(intended[ix], end)
                mask = np.arange(4) <= actual[:, None]
                require(np.array_equal(actual, last) and np.array_equal(ledger[mask], receipts[ix][mask])
                        and (ledger[~mask] == -1).all(), "exit and payment")
                ref = out[ix][np.arange(len(state)), last]
                err = max(err, float(abs(ref-state).max()))
                changed += int((decode_text(state) != decode_text(ref)).sum())
                steps += int(mask.sum())
                delivered += len(last)
    require(err < 1.e-10 and changed == 0 and server.calls-count == 4*(len(x)*12+steps), "actual ledger")
    choice, subject = evaluate(h, w, ids, runs, intended)
    full = evaluate(h, w, ids, runs, np.full(len(x), 3, int))[0]
    print(t, name, delivered, flush=True)
    return t, name, dict(tree=choice, full=full, policy=k, calls=server.calls-count,
                        steps=steps, delivered=delivered, error=err, changed=changed), subject


def compare(models, stats):
    out = {}
    for t in OFFSETS:
        for first, second, tag in contrasts():
            delta = stats[t][first]-stats[t][second]
            a, b = (models[t][k]["tree"] for k in (first, second))
            wins, losses = int((delta > 1.e-12).sum()), int((delta < -1.e-12).sum())
            out[f"{t}__{first}__{second}"] = dict(kind=tag, wins=wins, losses=losses,
                p=sign_p(wins, losses), actor=float(delta.mean()), difference=a["ce"]-b["ce"])
    require(len(out) == 96, "both offsets")
    adjusted = 0.
    for i, row in enumerate(sorted(out.values(), key=lambda v: v["p"])):
        adjusted = max(adjusted, min(1., (96-i)*row["p"]))
        row["holm"] = adjusted
    return out


def panel(data, t, source, scale):
    take = data["t"] == t
    x, y, ids = (data[k][take] for k in ("x", "y", "ids"))
    require(len(np.unique(ids)) == 24 and len(x) <= 24*60, "coverage")
    _, pred, _ = propose_content(source, x)
    h = history(pred, scale, read_meta("train")["cuts"])[0]
    return x, y, ids, h, weights(ids)


def run(root, rav, image):
    global FIT, ROOT, IMAGE, BOOK, PANELS, SERVER
    torch.set_num_threads(1)
    FIT, BOOK = locked(), lock()
    ROOT, IMAGE, SERVER = root, image, None
    source = read(root, "train")
    engine = Runtime(root, image, BOOK)
    data, errors = load(rav)
    PANELS = {t: panel(data, t, source, engine.scale) for t in OFFSETS}
    controls = {t: control(t) for t in OFFSETS}
    results, actors = ({t: {} for t in OFFSETS} for _ in range(2))
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for t, name, row, s in pool.map(score, product(OFFSETS, groups())):
            results[t][name] = row
            actors[t][name] = s
    comparison = compare(results, actors)
    return dict(models=results, comparisons=comparison, controls=controls, failures=errors,
                short=2880-len(data["x"])-2*errors, data=identity(data), manifest=MANIFEST,
                source_bytes=sum(r[1] for r in release(rav)), elf=ELF,
                decoder=subprocess.check_output(["ffmpeg", "-version"]).decode().splitlines()[0],
                sources={k: digest(k) for k in ("RAV_TRANSFER.md", "rav_reader.py", "rav_metric.py",
                    "rav_eval.py", "test_rav_metric.py", "bilateral-stop.json", "bilateral_live.py",
                    "bilateral_eval.py", "av_extract.py", "audience_live.py", "exit_live.py", "debit.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("rav-results.json"), run(Path(os.environ["AV_CACHE"]), Path(os.environ["RAV_ROOT"]),
                                      Path(sys.argv[1])))
