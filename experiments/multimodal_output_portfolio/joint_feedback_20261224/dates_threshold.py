"""Exact horizon comparison for a fixed pair of policies and a common delivery clock."""
import json
import math
from pathlib import Path
import numpy as np

from av_data import digest, dump
from av_opt import ETA
from resource_opt import require


def transform(v):
    return np.exp(-ETA*np.asarray(v))


def switch(left, right):
    gap = transform(left)-transform(right)
    d, e = gap[-1], gap[:3]
    require(d > 0. and max(e) < 0., "opposing advantages")
    roots = d/(d-e)
    critical = d/(d-e.mean())
    require(np.min(roots) <= critical <= max(roots) and
            abs((1.-critical)*d+critical*e.mean()) < 1.e-12, "crossing")
    return dict(each=roots.tolist(), even=critical, possible=min(roots), certain=max(roots))


def region(left, right):
    gap = transform(left)-transform(right)
    a, b = gap[-1], gap[:3].mean()
    if min(a, b) >= 0.:
        return dict(preferred="never" if max(a, b) > 0. else "tie")
    if max(a, b) <= 0.:
        return dict(preferred="always")
    return dict(preferred="above" if b < 0. else "below", crossing=a/(a-b))


def scan():
    results = json.loads(Path("dates-results.json").read_bytes())
    rows = {}
    for key, panel in results["panels"].items():
        opt = panel["policies"]
        main = opt[panel["primary"]]["stages"]
        for r in opt.values():
            u = -math.log(transform(r["stages"]).mean())/ETA
            require(abs(u-r["values"]["fixed"]) < 1.e-11, "clock identity")
        rows[key] = dict(wait=switch(main, opt["forward_dist_wait"]["stages"]),
                         against={k: region(main, v["stages"]) for k, v in opt.items()})
    return dict(data=digest("dates-results.json"), panels=rows)


if __name__ == "__main__":
    d = scan()
    for k, v in d["panels"].items():
        print(k, v["wait"], v["against"]["forward_dist_preset"])
    dump(Path("dates-threshold.json"), d)
