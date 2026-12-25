"""Public checks of ten contrasts and the two independent protection decisions."""
from math import comb
from statistics import mean
import sys
from nine import PAIRS, ARMS, compute, decision
from nine_lock import check
from verify_spoken import read, require, small, sources
from verify_switching import verify as switching
from verify_filtered import verify as filtered
from verify_shield import verify as shield
from verify_exchange import verify as exchange
from verify_boundary import verify as boundary
from verify_cushion import verify as cushion
from verify_syntax import SEEDS


def verify(stage="dev"):
    check()
    for v in (filtered, shield, exchange, switching, boundary, cushion):
        v(stage)
    r = read(f"nine-{stage}.json")
    sources(r)
    require(r["n"] == (3868 if stage == "dev" else 8878) and r["people"] == (4 if stage == "dev" else 9))
    require(r["stage"] == stage and set(r["family"]) == set(PAIRS) and set(r["scores"]) == set(ARMS))
    old = {}
    pairs = []
    for typ in ("exchange", "boundary", "switching", "cushion"):
        table = read(f"{typ}-{stage}-"+("live" if typ == "cushion" else "scores")+".json")
        old.update(table["scores"])
        pairs.extend(table["comparisons" if typ in ("exchange", "cushion") else "contrasts"])
    for k, full in ARMS.items():
        require(old[full] == r["scores"][k])
    ce = {k: v["ce"] for k, v in r["scores"].items()}
    order = sorted(PAIRS, key=lambda k: r["family"][k]["p"])
    level = 0.
    for rank, key in enumerate(order):
        z = r["family"][key]
        small(z["pooled"]-compute(key, ce))
        a, b = z["above"], z["below"]
        n = a+b
        require(n+z["ties"] == r["people"] and z["low"] <= z["average"] <= z["high"])
        small(z["p"]-min(1., sum(2*comb(n, i) for i in range(min(a, b)+1))/2**n))
        level = max(level, min(1., z["p"]*(10-rank)))
        small(z["holm"]-level)
        sign = 1 if a > b else -1 if a < b else 0
        if level > .05 or sign*z["average"] <= 0. or sign*z["pooled"] <= 0.:
            sign = 0
        require(z["direction"] == sign)
        if key == "D-C-B+A":
            small(z["average"]-r["family"]["D-C"]["average"]+r["family"]["B-A"]["average"])
        else:
            low, high = key.split("-")
            refs = [t for t in pairs if (t["candidate"], t["reference"]) == (ARMS[low], ARMS[high])]
            if key == "P-O":
                refs = [t for t in pairs if (t["candidate"], t["reference"]) ==
                        ("centered_protected", "centered_disabled")]
            if key == "F-O":
                refs = [t for t in pairs if (t["candidate"], t["reference"]) ==
                        ("centered_cushion", "centered_disabled")]
            require(len(refs) == 1)
            for field in ("above", "below", "p", "average", "low", "high"):
                small(z[field]-refs[0][field])
    require(all(r["paid"].values()) and set(r["paid"]) == {"P", "F", "D"})
    for k in ("P", "F", "D"):
        small(r["scores"][k]["cost"]-r["scores"]["O"]["cost"])
        small(r["scores"][k]["production"]-r["scores"]["O"]["production"])
    require(r["stress"]["P"] == read(f"switching-{stage}-scores.json")["effects"]["centered_protected"])
    require(r["stress"]["F"] == read(f"cushion-{stage}-live.json")["risk"]["centered"])
    floor = read("cushion-plans.json")["schedules"]["centered"]["second"]["floor"]
    require(r["decisions"] == decision(r["family"], r["stress"], floor, r["paid"]))
    syn = read(f"syntax-{stage}-eval.json")
    base = read(f"syntax-{stage}-base.json")
    sources(syn)
    sources(base)
    require(len(syn["models"]) == 54 and base["n"] == r["n"])
    for name, f in syn["average"].items():
        for k, x in f.items():
            small(x-mean(syn["models"][f"{name}_{s}"]["means"][k] for s in SEEDS))
            small(x-r["overlap"]["all"]["average"][name][k])
    for group in ("full", "suffix"):
        n = r["overlap"]["seen_"+group]["n"]
        require(n == base["overlap"][group]["count"] and n+r["overlap"]["new_"+group]["n"] == r["n"])
    print("family", stage, [(k, v["direction"]) for k, v in r["family"].items()])
    print("decisions", r["decisions"])


if __name__ == "__main__":
    verify(*sys.argv[1:])
