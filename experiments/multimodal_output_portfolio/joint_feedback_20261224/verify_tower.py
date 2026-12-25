"""Recompute aggregate checks. No ML dependencies and no loading example data or weights."""
from hashlib import sha256
from math import sqrt, fsum, isfinite
from pathlib import Path
import subprocess
import sys

from verify_spoken import require, read, sources, sha

STAGE = "12b4a9f29bf140f52c61ba0c0664b38a4b0f65e20ccda7e06c81fd825841b3a9"
RADII = (0., 2.**-10, 2.**-8, 2.**-6)


def close(a, b):
    require(isfinite(a) and abs(a-b) < 2.e-12)


def gradient():
    pilot, group = [read("tower-"+k+".json") for k in ("first", "aggregate")]
    # Transport on the original machine preceded the portable cached reader.
    raw = subprocess.run(["patch", "-s", "--fuzz=0", "-o", "-", "join_base.py", "tower-join.patch"],
                         check=True, capture_output=True).stdout
    require(pilot["sources"].pop("join_base.py") == sha256(raw).hexdigest() == STAGE)
    sources(pilot)
    sources(group)
    deps = read("tower-dependencies.json")
    require(len(deps) == 39 and all(Path(k).name == k and k.endswith(".whl") and len(v) == 64
                                   for k, v in deps.values()))
    ref = read("join-freeze.json")["fit"]["fixed_update"]
    replay = read("join-replay.json")
    for n, z in ((1, pilot["gradient"]), (8, group["gradient"])):
        require(z["manifest"] == sha("join-freeze.json") and z["checkpoint"] == ref["file"] and
                z["revision"] == replay["revision"] and z["original"] == pilot["gradient"]["original"])
        require(z["encoders"] == 4*n and z["samples"] == n and min(z["cotangent_l2"]) > 0.
                and len(z["timings"]) == 4 and sum(z["timings"]) < z["seconds"])
        require(z["absolute"] < 2.e-6 and z["relative"] < 1.e-5)
        g = z["groups"]
        require(sum(x["n"] for x in g.values()) == 745196716 and sum(x["tensors"] for x in g.values()) == 890
                and g["hepta"]["n"] == 825228 and g["suffix"]["n"] == 918528)
        require(all(r["n"] == r["connected"] and not r["absent"] and
                    0 < r["nonzero"] <= r["connected"] and 0. < r["norm"] < float("inf") for r in g.values()))
    close(replay["utility"]["train"], group["gradient"]["base_ce"])
    print("connected and nonzero", sum(r["connected"] for r in g.values()), sum(r["nonzero"] for r in g.values()))
    return group["gradient"], ref


def search(g, ref):
    lock = read("tower-search.json")
    sources(lock)
    require(lock["restored"] and lock["n"] == 8 and set(lock["arms"]) == {"tail", "prefix", "full"})
    tail = {"hepta", "suffix"}
    groups = g["groups"]
    methods = {"tail":tail, "prefix":set(groups)-tail, "full":set(groups)}
    choices = {}
    for arm, sel in lock["arms"].items():
        keys = methods[arm]
        norm = sqrt(fsum(groups[k]["norm"]**2 for k in keys))
        require([p["radius"] for p in sel["points"]] == list(RADII))
        for r in sel["points"]:
            close(r["norm"], norm)
            close(r["ce"]-g["base_ce"], r["gain"])
            if r["radius"] == 0.:
                require(r["movement"] == r["clamps"] == r["gain"] == r["seconds"] == 0. and
                        r["weights"] == g["original"] and not r["changed"])
            else:
                require(set(r["changed"]) == keys and all(0 < v <= groups[k]["n"] for k, v in r["changed"].items()))
                require(0. < r["predicted"] <= r["movement"]*norm+1.e-12 and r["weights"] != g["original"])
            for k, key in (("hepta", "hepta"), ("suffix", "encoder")):
                require((r[k] == ref[key]) == (k not in keys or r["radius"] == 0.))
        choice = max(sel["points"], key=lambda p: (p["ce"], -p["radius"]))
        require(choice == sel["best"])
        choices[arm] = choice
    print("training", {k: (r["radius"], r["gain"]) for k, r in choices.items()})
    return choices


def evaluation(choices):
    r = read("tower-evaluation.json")
    sources(r)
    require(r["restored"])
    for group in ("train", "evaluation"):
        h = r[group]
        old = read("join-hard.json")[group]["both"]["arms"]["fixed_update"]
        scores = h["scores"]
        require(h["n"] == 8 and set(scores) == {"base", *choices} and len(h["pairs"]) == 5)
        close(scores["base"]["soft"]["ce"], read("join-replay.json")["utility"][group])
        close(scores["base"]["hard"]["ce"], old["policy"])
        close(scores["base"]["hard_direct"]["ce"], old["immediate"])
        for name, s in scores.items():
            if name in choices and group == "train":
                close(s["soft"]["ce"], choices[name]["ce"])
            require(s["oracle"]["ce"]+2.e-12 >= max(s["hard"]["ce"], s["hard_direct"]["ce"]))
            require(s["expected_soft"]+2.e-12 >= s["soft"]["mean"] and
                    s["expected_hard"]+2.e-12 >= s["hard"]["mean"] and 0. <= s["stop"] <= 1.)
            for k in ("oracle", "hard", "hard_direct", "soft", "soft_direct"):
                require(s[k]["mean"]+1.e-12 >= s[k]["ce"])
        for pair, data in h["pairs"].items():
            a, b = pair.split("-")
            require(set(data) == {"soft", "hard", "soft_direct", "hard_direct"})
            for key, q in data.items():
                close(q["change"], scores[a][key]["ce"]-scores[b][key]["ce"])
                close(q["average"], scores[a][key]["mean"]-scores[b][key]["mean"])
                require(q["wins"]+q["losses"] <= 8 and q["worst"]-1.e-14 <= q["average"] <= q["best"]+1.e-14
                        and q["omission"][0] <= q["omission"][1])
        print(group, "full vs base", {k:v["change"] for k, v in h["pairs"]["full-base"].items()})


if __name__ == "__main__":
    selected = search(*gradient())
    if sys.argv[1:] != ["train"]:
        evaluation(selected)
