"""Reprice aggregated returns, verify matched parameters, decompose timing and budget."""
import math
from statistics import mean
import sys
import json
from pathlib import Path
from verify_spoken import sources
from verify_pooled import SEEDS, receipt, sha, read, require, check_score, aggregate

SCORES = ("off", "same", "historical", "dynamic", "mean_mix", "off_mix")


def validate(row, scale):
    s = row["scores"]
    require(set(s) == set(SCORES))
    for value in s.values():
        check_score(value, scale)
    for k in ("cost", "buy_text", "buy_light", "buy_energy", "buy_motion"):
        require(abs(s["same"][k]-s["dynamic"][k]) < 1.e-12)
    for endpoints in row["fit"].values():
        a, b, q, r, u, v = endpoints
        require(all(math.isfinite(x) for x in endpoints))
        require(a <= b+1.e-10 and 0. <= q <= r <= 1. and r-q <= 2.**(-24))
        require(a-1.e-10 <= u <= v+1.e-10 and v <= b+1.e-10)
        require(q*2**24 == int(q*2**24) and r*2**24 == int(r*2**24))
        require((q == 0. or u <= 1.e-9) and (r == 1. or v >= -1.e-9))
    mat = row["contribution"]
    require(len(mat) == 4 and all(len(line) == 4 for line in mat))
    signed = sum(map(sum, mat))
    require(row["penalty"]+1.e-12 >= row["minimum"] >= -1.e-9)
    require(abs(s["same"]["bounded"]-s["dynamic"]["bounded"]-signed+row["penalty"]) <= 2.e-12)


def summarize(rows):
    m = [[mean(r["contribution"][t][k] for r in rows) for k in range(4)] for t in range(4)]
    scores = {key: aggregate([r["scores"][key] for r in rows]) for key in SCORES}
    ce = {k: s["ce"] for k, s in scores.items()}
    paired = [aggregate([r["scores"]["dynamic"]])["ce"]-
              aggregate([r["scores"]["same"]])["ce"] for r in rows]
    return dict(ce=ce, assignment=ce["dynamic"]-ce["same"], level=ce["same"]-ce["off"],
                training_mean_delta=ce["historical"]-ce["same"],
                linear=sum(map(sum, m)), penalty=mean(r["penalty"] for r in rows),
                matrix=m, paired=paired, q={k: [r["fit"][k][2] for r in rows] for k in ("mean", "off")})


def solve():
    base = receipt("pooled-feedback")
    src = read("timing-source.json")
    sources(src)
    attempt = read("timing-compute.json")
    require(attempt["state"] == "REJECTED" and attempt["disposition"] == "released_not_dispatched")
    require(not attempt["owned_runtime"] and not attempt["owned_kernel"])
    require(attempt["kernel_submit_attempts"] == attempt["runtime_submit_attempts"] == 0)
    new = read("timing-cpu.json")
    require(new["program"] == src["program"] == attempt["source_sha256"] and new["source"] == src["array"])
    require(new["device"] == "cpu" and new["runner"] == sha("timing_cpu.py") and new["gap"] < 3.e-5)
    for k in ("source", "n", "steps", "batch", "items", "scales", "draws"):
        require(base[k] == new[k])
    out = {}
    different, error, cross_error = [], 0., 0.
    for key, treatments in (("anchor", ["date", "unlimited"]), ("limit", ["small", "large"])):
        group = new["groups"][key]
        rows = group["records"]
        require(len(rows) == len(set(group["final"])) == 24 and group["replay"] < 2.e-5)
        first = base["groups"][key]["records"]
        require(group["initial"] == [r["initial"] for r in first])
        for i, r in enumerate(rows):
            validate(r, new["scales"][0])
            if group["final"][i] != first[i]["final"]:
                different.append([key, i])
            for s, orig in (("dynamic", "score"), ("off", "disabled")):
                for name, x in first[i][orig].items():
                    local = new["prior_evaluator"][key][s][i][name]
                    error = max(error, abs(r["scores"][s][name]-local))
                    cross_error = max(cross_error, abs(x-local))
            if key == "anchor" and i%2 == 0:
                require(r["scores"]["dynamic"] == r["scores"]["off"] and
                        max(map(abs, sum(r["contribution"], []))) < 1.e-13 and
                        abs(r["penalty"]) < 1.e-13)
        for arm, label in enumerate(treatments):
            out[label] = {k: summarize([rows[8*s+2*j+arm] for s in range(len(SEEDS))])
                          for j, k in enumerate("ABCD")}
    require(error < 2.e-5)
    names = ["timing-source.json", "timing-cpu.json", "timing_cpu.py", "timing-compute.json", "verify_timing_value.py",
             "verify_pooled.py", "pooled-feedback-gpu.json", "pooled-feedback-effects.json"]
    return dict(conditions=out, mismatches=different, max_error=error, device_max_difference=cross_error, sources={k: sha(k) for k in names})


if __name__ == "__main__":
    out = solve()
    if sys.argv[1:] == ["write"]:
        Path("timing-effects.json").write_text(json.dumps(out, indent=2, sort_keys=True, allow_nan=False)+"\n")
    require(read("timing-effects.json") == out)
    print(len(out["mismatches"]), out["max_error"])
    for key, v in out["conditions"].items():
        print(key, [(k, round(rec["assignment"], 7), round(rec["level"], 7)) for k, rec in v.items()])
