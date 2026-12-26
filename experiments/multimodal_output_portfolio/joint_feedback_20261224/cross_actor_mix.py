"""Fit two capital objectives on cross-fitted or reused calibration paths."""
from itertools import product
import json
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump
from bank_data import read
from bank_opt import deliver
from cross_mix import Mix, ORDER, combine
from cross_paths import full, excluded, support, diagnostics
from resource_opt import require


def locks(root):
    reserve = json.loads(Path("reserve-freeze.json").read_bytes())
    cross = json.loads(Path("cross-actor-freeze.json").read_bytes())
    require(all(digest(k) == v for k, v in reserve["inputs"].items())
            and all(digest(k) == v for k, v in cross["sources"].items()), "training identities")
    return reserve, cross


def fit(root):
    tables = locks(root)
    groups, models = {}, {}
    for subset, anchor in product(("ordinary", "script"), ("L", "H")):
        d = read(root, "cal", subset)
        a, c, train = excluded(root, subset, anchor, d, tables)
        fullset = full(root, subset, anchor, d, tables)
        for method, orders, count in (("excluded", a, c), ("reused", fullset, support(d, d))):
            tag = f"{subset}_{anchor}_{method}"
            info = diagnostics(d, orders, count)
            if method == "excluded":
                info["train_delta"] = dict(zip(ORDER, train.tolist()))
            groups[tag] = info
            for obj in ("fixed", "floor"):
                key = tag+"_"+obj
                prob = Mix(d, orders, obj)
                result = prob.fit()
                x = np.array(result["x"])
                z = combine(orders, x)
                y = deliver(d["prior"], d["y"], d["offers"], z, d["scale"])[0]
                ce = -np.log(prob.law @ np.exp(-.25*y.ravel()))/.25
                criterion = min(ce-prob.initial) if obj == "floor" else ce[0]
                require(abs(criterion-result["value"]) < 1.e-10, "direct utility")
                result["check"] = float(abs(criterion-result["value"]))
                models[key] = result
                print(key, "%.7f" % result["value"], "%.3g" % result["gap"], result["steps"], flush=True)
    return dict(models=models, diagnostics=groups, order=ORDER, sources={k: digest(k) for k in (
        "CROSS_ACTOR.md", "cross-actor-freeze.json", "reserve-freeze.json", "cross_mix.py",
        "cross_paths.py", "cross_actor_mix.py", "bank_data.py", "bank_opt.py", "bank_policy.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("cross-mix-freeze.json"), fit(Path(os.environ["AV_CACHE"])))
