"""Distinguish terminal holdings from holdings averaged over the random expiry."""
from itertools import product
import os
import sys
from pathlib import Path
import numpy as np
import torch

from av_data import dump, digest, identity
from debit import PRICES, UNIT
from exchange import RISKS
from exchange_fit import saved, restore, SEEDS
from filtered_data import load
from filtered_eval import summaries
from filtered_live import NAMES
from resource_opt import require
from syntax_data import BODIES
from verify_ewt import read


@torch.inference_mode()
def run(root, stage):
    torch.set_num_threads(1)
    fit = saved()
    data = load(root, stage)
    n, w = len(data["x"]), data["w"]
    results = {}
    evidence = read(f"exchange-{stage}-live.json")
    keys = [NAMES.index("buy_"+j) for j in ("text", "image", "energy", "motion")]
    for body, risk, seed in product(BODIES, RISKS, SEEDS):
        name = f"{body}_exchange_{risk}_{seed}"
        model = restore(root, name, fit)
        reference = np.array(fit["fits"][name]["schedule"])*UNIT
        require((reference == reference.astype(np.int64)).all(), "exact integer base")
        reference = reference.astype(np.int64)
        with np.load(root/"exchanges"/f"{stage}-{name}.npz", allow_pickle=False) as z:
            a = dict(z)
        require(identity(a) == evidence["results"][name]["arrays"] and np.array_equal(a["ids"], data["ids"]),
                "executed recordings")
        chunks = []
        for i in range(0, n, 256):
            x = torch.from_numpy(data["x"][i:i+256])
            trades = model(x, "exchange", True)[0].numpy()*UNIT
            count = trades.astype(np.int64)
            require(np.array_equal(trades, count), "integer positions")
            chunks.append(count*PRICES)
        capital = np.concatenate(chunks)
        terminal = abs(capital.sum(1)-reference.sum(0)).max()
        daily = abs(capital.sum(2)-reference.sum(1)).max()
        require(terminal == daily == 0, "margins")
        views = {"on": capital, "off": np.broadcast_to(reference, capital.shape)}
        means, errors, ce = {}, [], {}
        for strategy, r in views.items():
            cumulative = r.cumsum(1)/PRICES/UNIT
            actual = a[strategy][:, keys]
            err = abs(cumulative.mean(1)-actual).max()
            require(err < 1.e-13, "same paid average")
            errors.append(float(err))
            means[strategy] = np.einsum("n,ntj->tj", w, cumulative).tolist()
            ce[strategy] = summaries(a[strategy], data["ids"], a["preference"])[0]["ce"]
        results[name] = dict(share=means, terminal=int(terminal), daily=int(daily), gap=max(errors),
                             units=identity(dict(capital=capital)), ce=ce)
        print(name, daily, terminal, max(errors), flush=True)
    names = ("exchange_margins.py", "exchange-fits.json", f"exchange-{stage}-live.json",
             f"exchange-{stage}-scores.json", "exchange_fit.py", "exchange.py", "filtered_eval.py")
    return dict(n=n, stage=stage, models=results, sources={k: digest(k) for k in names})


if __name__ == "__main__":
    os.umask(0o077)
    phase = sys.argv[1]
    require(phase in ("dev", "test"), "stage")
    dump(Path(f"exchange-{phase}-margins.json"), run(Path(os.environ["GRID_ROOT"]), phase))
