"""Check pooled GPU execution, Q24 outcomes, matched runs and factorial interactions."""
from itertools import product
from math import isfinite, log, exp, log1p
from pathlib import Path
from statistics import mean
import json
import struct
from verify_ewt import sha, read
from verify_spoken import require, sources, small

SEEDS = (6101, 6102, 6103)


def potential(x, exponential=False):
    if exponential:
        a, b = log(.5/.4)-.4*x, log(.5/2.)-2.*x
        return max(a, b)+log1p(exp(-abs(a-b)))
    out = 0.
    for eta in (.4, 2.):
        rate = 4.*eta/1.2
        z = rate*(.6-x)
        smooth = (max(z, 0.)+log1p(exp(-abs(z)))-log(2.))/rate
        out += .5*exp(-eta*.6)*(1./eta+.4*(.6-x)+1.2*smooth)
    return out


def invert(v, exponential=False):
    a, b = -1024., 16.
    while potential(a, exponential) < v:
        a *= 2.
    for _ in range(80):
        c = (a+b)/2.
        if potential(c, exponential) > v:
            a = c
        else:
            b = c
    return (a+b)/2.


def check_score(a, scale):
    require(all(isfinite(x) for x in a.values()))
    small(a["text"]*struct.unpack("f", struct.pack("f", scale))[0]-a["nll"])
    q = [a["buy_"+key] for key in ("text", "light", "energy", "motion")]
    require(min(q) >= 0. and max(q) <= 1. and sum(q[i]*p for i, p in enumerate((4, 8, 8, 16))) <= 15.)
    loss = [a[k] for k in ("text", "light", "energy", "motion")]
    require(min(loss) >= 0. and a["return"] <= 1.-sum(loss)/8.-max(loss)/2.-a["cost"]+1.e-7)
    require(invert(a["bounded"]) < a["return"]+1.e-6 and invert(a["exp_log"], True) < a["return"]+1.e-6)


def aggregate(rows):
    avg = {k: mean(z[k] for z in rows) for k in rows[0]}
    top = max(z["exp_log"] for z in rows)
    avg["exp_log"] = top+log(mean(exp(z["exp_log"]-top) for z in rows))
    avg["ce"] = invert(avg["bounded"])
    avg["exp_ce"] = invert(avg["exp_log"], True)
    return avg


def receipt(name):
    source = read(name+"-source.json")
    info = read(name+"-compute.json")
    file = name+"-gpu.json"
    out = read(file)
    sources(source)
    require(info["state"] == "COLLECTED" and info["release"] == "released" and info["compute_succeeded"])
    require(info["source_sha256"] == source["program"] and info["artifact"]["sha256"] == sha(file))
    require(info["artifact"]["size"] == Path(file).stat().st_size and not info["missing"])
    require(info["actual_spec"]["accelerator"] == "T4" and info["adapter_submissions"] == 1)
    require("T4" in out["device"] and out["cuda"] and out["peak"] > 0 and out["source"] == source["array"])
    require(out["items"] == source["samples"] and out["batch"] == 256 and out["gap"] < 3.e-5)
    return out


def solve():
    model = receipt("pooled")
    require(model["steps"] == 512 and model["n"] == 2299 and len(set(model["draws"])) == 3)
    scale = model["scales"][0]
    runs = model["records"]
    require(len(runs) == len(set(x["final"] for x in runs)) == 24)
    check_score(model["retain"], scale)
    for seed in SEEDS:
        paired = [r for r in runs if r["seed"] == seed]
        require(len(paired) == 8 and len(set(x["initial"] for x in paired)) == 1)
        for record in paired:
            require(record["trace"][-1][0] == 512 and record["initial"] != record["final"])
            check_score(record["score"], scale)
    groups, diffs = {}, {}
    for mode, feedback in (("schedule", False), ("adaptive", True)):
        panel = {}
        for memory, risk in product((0, 1), repeat=2):
            group = [x["score"] for x in runs if x["feedback"] == feedback and
                     x["memory"] == memory and x["risk"] == risk]
            require(len(group) == 3)
            key = "ABCD"[memory*2+risk]
            panel[key] = aggregate(group)
        groups[mode] = panel
        for target in ("ce", "exp_ce", "return", "nll"):
            a, b, c, d = [panel[k][target] for k in "ABCD"]
            diffs[mode+"_"+target] = dict(ba=b-a, dc=d-c, db=d-b, interaction=(d-c)-(b-a))
    data = dict(arms=groups, contrasts=diffs, retain=aggregate([model["retain"]]), sources={
        k: sha(k) for k in ("pooled-source.json", "pooled-compute.json", "pooled-gpu.json", "verify_pooled.py")})
    return data


if __name__ == "__main__":
    import sys
    record = solve()
    if sys.argv[1:] == ["write"]:
        Path("pooled-effects.json").write_text(json.dumps(record, sort_keys=True, indent=2, allow_nan=False)+"\n")
    require(record == read("pooled-effects.json"))
    for key, rows in record["arms"].items():
        print(key, [(k, round(r["ce"], 7), round(r["exp_ce"], 6)) for k, r in rows.items()])
    print(record["retain"]["ce"])
