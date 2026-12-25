"""Build private tangent prices and publish only mixed, downward rounded supports."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import multiprocessing as mp
import os
from pathlib import Path
import torch
from av_data import digest, dump
from cone_prices import prices, columns, Rows, S
from cushion_fit import BODIES, load, build, saved
from resource_opt import require
from verify_cone import maximum


def trial(body):
    m = build(ROOT, DATA, FIT, body)
    price = prices(m)
    err = columns(m, price)
    history, mixed = Rows(m, price).find()
    units = maximum(mixed)
    print(body, err, units, units/S, history, flush=True)
    require(units > 0, "integer positivity")
    return body, dict(error=err, averages=mixed, units=units, search=history,
                      table=sha256(price.tobytes()).hexdigest())


def run(root):
    global ROOT, DATA, FIT
    ROOT = root
    torch.set_num_threads(1)
    DATA, FIT = load(root, "dev"), saved()
    names = ("cone_prices.py", "cone_run.py", "test_cone.py", "verify_cone.py", "cushion-plans.json",
             "switching_market.py", "switching.py", "exchange-fits.json", "filtered-train.json",
             "spoken-dev-panel.json")
    with ProcessPoolExecutor(3, mp_context=mp.get_context("fork")) as pool:
        records = dict(pool.map(trial, BODIES))
    return dict(scale=S, n=len(DATA["ids"]), rows=records, sources={k: digest(k) for k in names})


if __name__ == "__main__":
    dump(Path("cone-prices.json"), run(Path(os.environ["GRID_ROOT"])))
