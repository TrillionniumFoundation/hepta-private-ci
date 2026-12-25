"""Intersect the no-change directional price test with a fixed positive switch mass."""
import json
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump
from bank_data import read
from cross_actor_mix import locks
from cross_mix import Mix, bundle
from cross_paths import excluded
from resource_opt import require


def run(root):
    tables = locks(root)
    info = json.loads(Path("cross-mix-freeze.json").read_bytes())
    rows = {}
    for subset in ("ordinary", "script"):
        d = read(root, "cal", subset)
        for anchor in ("L", "H"):
            plans, _, _ = excluded(root, subset, anchor, d, tables)
            p = Mix(d, plans, "floor")
            require(np.all(p.ties.sum(1) == 1), "unique at the reference")
            def switch(x):
                lo, prices = p.direction(np.r_[0., x])
                return lo, prices[:, 1:]
            reduced = bundle(switch, p.d-1)
            direct = p.direction(p.anchor)[1][:, 1:]
            weakest = float(direct.max(1).min())
            key = subset+"_"+anchor+"_excluded_floor"
            full = info["models"][key]
            require(reduced["upper"] < weakest+1.e-10
                    and abs(full["direction"]["upper"]-max(0., reduced["upper"])) < 1.e-9,
                    "restricted direction")
            use = 1.-full["x"][0]
            require(full["value"] <= use*reduced["upper"]+1.e-10, "all update sizes")
            rows[key] = dict(bound=reduced, single_actor=weakest, update=use, gain=full["value"],
                             guard=use*reduced["upper"])
    return dict(arms=rows, sources={k: digest(k) for k in (
        "cross_direction.py", "cross-mix-freeze.json", "cross_mix.py", "cross_paths.py")})


if __name__ == "__main__":
    result = run(Path(os.environ["AV_CACHE"]))
    dump(Path("cross-direction.json"), result)
    for key, row in result["arms"].items():
        print(key, row["bound"]["upper"], row["single_actor"])
