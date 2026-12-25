"""Replay the new task and separate the deployment intervention from whole-training effects."""
from itertools import product
import json
import math
from pathlib import Path
import sys

from verify_pooled import SEEDS, receipt, sha, read, require, check_score, aggregate

TARGETS = ("ce", "return", "exp_ce", "nll", "light", "energy", "motion", "buy_energy", "cost")
CONDITIONS = ("date", "unlimited", "small", "large", "late_small", "late_large")


def solve():
    experiment, first = receipt("pooled-feedback"), receipt("pooled")
    require(experiment["source"] == first["source"] and experiment["steps"] == first["steps"] == 512
            and experiment["draws"] == first["draws"] and experiment["n"] == first["n"] == 2299)
    require(max(abs(a-b) for a, b in zip(experiment["scales"], first["scales"])) < 1.e-11)
    require(max(abs(v-first["retain"][k]) for k, v in experiment["retain"].items()) < 1.e-6)
    keys = list(product(SEEDS, (0, 1), (0, 1), (0, 1)))
    result = {}
    for block, offset in (("anchor", 0), ("limit", 2), ("delayed", 4)):
        rows = experiment["groups"][block]["records"]
        require(len(rows) == len({v["final"] for v in rows}) == 24)
        for j, (seed, memory, risk, arm) in enumerate(keys):
            row = rows[j]
            require((row["seed"], row["memory"], row["risk"], row["arm"]) == (seed, memory, risk, arm))
            require(row["initial"] == first["records"][j]["initial"] and row["trace"][-1][0] == 512)
            check_score(row["score"], experiment["scales"][0])
            check_score(row["disabled"], experiment["scales"][0])
            if block == "anchor":
                if arm == 0:
                    require(row["score"] == row["disabled"])
            else:
                if block == "delayed":
                    require(row["boundary"] == experiment["groups"]["anchor"]["records"][j-arm]["boundary"])
                tv, gap, deviation, excess = row["variation"]
                require(0. < tv < math.tanh((.25+.5*arm)/2.)+1.e-6 and gap < 1.e-6)
                require(0. <= deviation <= 15. and excess < 2.e-5)
        for j in (0, 1):
            title = CONDITIONS[offset+j]
            data = result[title] = {}
            for k, name in enumerate("ABCD"):
                units = [rows[i] for i in (2*k+j, 8+2*k+j, 16+2*k+j)]
                outcomes = aggregate([v["score"] for v in units])
                off = aggregate([v["disabled"] for v in units])
                paired = [aggregate([v["score"]])["ce"]-aggregate([v["disabled"]])["ce"] for v in units]
                data[name] = dict(score=outcomes, off=off, usage={a: outcomes[a]-off[a] for a in TARGETS},
                             trained={a: outcomes[a]-result["date"][name]["score"][a] for a in TARGETS}
                             if title != "date" else None, paired=paired)
                if block != "anchor":
                    data[name]["variation"] = [max(v["variation"][b] for v in units) for b in range(4)]
    return dict(branches=result, sources={k: sha(k) for k in ("pooled-feedback-source.json",
             "pooled-feedback-compute.json", "pooled-feedback-gpu.json", "pooled-source.json",
             "pooled-compute.json", "pooled-gpu.json", "verify_pooled_feedback.py", "verify_pooled.py")})


if __name__ == "__main__":
    r = solve()
    if sys.argv[1:] == ["write"]:
        Path("pooled-feedback-effects.json").write_text(json.dumps(r, indent=2, sort_keys=True, allow_nan=False)+"\n")
    require(r == read("pooled-feedback-effects.json"))
    for name, rows in r["branches"].items():
        print(name, [round(v["score"]["ce"], 8) for v in rows.values()],
              [round(v["usage"]["ce"], 8) for v in rows.values()])
