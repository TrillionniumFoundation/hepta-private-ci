"""Freeze cross-fitted proportions for the full, delayed-only and original classes."""
import json
import os
from pathlib import Path

import numpy as np
from after_paths import FAMILY, NAMES, frozen, out_of_fold
from av_data import digest, dump
from av_opt import ETA
from bank_data import read
from bank_opt import deliver
from cross_mix import Mix, bundle, combine
from resource_opt import require


def solve(d, paths, kind):
    model = Mix(d, paths, kind)
    fit = model.fit()

    def direction(v):
        score, planes = model.direction(np.r_[0., v])
        return score, planes[:, 1:]

    forced = bundle(direction, model.d-1)
    x = np.array(fit["x"])
    paid = combine(paths, x)
    y = deliver(d["prior"], d["y"], d["offers"], paid, d["scale"])[0]
    ce = -np.log(model.law @ np.exp(-ETA*y.ravel()))/ETA
    value = (ce-model.initial).min() if kind == "floor" else ce[0]
    error = float(abs(fit["value"]-value))
    require(error < 1.e-10 and fit["value"]-fit["initial"] <=
            (1.-x[0])*forced["upper"]+1.e-10, "forced switch")
    require(forced["value"] <= fit["direction"]["upper"]+1.e-10 and
            fit["direction"]["value"] <= max(0., forced["upper"])+1.e-10, "free switch")
    return dict(**fit, forced=forced, error=error)


def run(root):
    old = json.loads(Path("cross-mix-freeze.json").read_bytes())
    tables = frozen(root)
    models = {}
    for subset in ("ordinary", "script"):
        d = read(root, "cal", subset)
        for anchor in ("L", "H"):
            held = out_of_fold(root, tables, subset, anchor, d)
            for kind in ("fixed", "floor"):
                groups = {}
                for family, members in FAMILY.items():
                    key = f"{subset}_{anchor}_{family}_{kind}"
                    row = solve(d, held[:, members], kind)
                    groups[family] = models[key] = row
                    print(key, "%.7g" % row["forced"]["upper"], "%.7g" % (row["value"]-row["initial"]),
                          "%.2g" % row["gap"], flush=True)
                for family in ("prior", "protect"):
                    for part in (None, "direction", "forced"):
                        a, b = groups[family], groups["all"]
                        if part:
                            a, b = a[part], b[part]
                        require(a["value"] <= b["upper"]+1.e-10, "inclusion")
                prior = old["models"][f"{subset}_{anchor}_excluded_{kind}"]
                require(abs(prior["value"]-groups["prior"]["value"]) < 1.e-10 and
                        abs(np.array(prior["x"])-groups["prior"]["x"]).max() < 1.e-9, "old weights")
    return dict(models=models, names=NAMES, family=FAMILY, sources={k: digest(k) for k in (
        "after_paths.py", "after_mix.py", "AFTER.md", "after-freeze.json", "cross-mix-freeze.json",
        "reserve-freeze.json", "cross-actor-freeze.json", "cross_mix.py", "cross_paths.py",
        "bank-cal-data.json", "bank_data.py", "bank_policy.py", "bank_opt.py", "room.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("after-mix-freeze.json"), run(Path(os.environ["AV_CACHE"])))
