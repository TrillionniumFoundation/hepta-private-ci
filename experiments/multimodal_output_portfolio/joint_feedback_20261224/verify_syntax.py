"""Standard-library replay of paired draws, feature ablations and development strata."""
from itertools import product
from statistics import mean
from verify_ewt import read, sha
from verify_spoken import small, require, sources, panel

BODIES = ("leak", "centered", "gru")
SEEDS = (6101, 6102, 6103)
MODES = ("all", "text", "valid", "silent", "blind", "implicit")


def verify():
    f, b, e, c = (read("syntax-"+k+".json") for k in ("fits", "dev-base", "dev-eval", "dev-compare"))
    for a in (f, b, e, c):
        sources(a)
    require(panel("test")["counts"]["paired"] == 8878 and f["rows"] == 19412)
    require(f["steps"] == 1536 and f["batch"] == 128 and len(f["fits"]) == 54)
    require(len(set(r["final"] for r in f["fits"].values())) == 54)
    require(len(e["models"]) == 54 and len(e["average"]) == 18)
    for seed in SEEDS:
        require(len(set(r["indices"] for name, r in f["fits"].items() if name.endswith(str(seed)))) == 1)
        for k in MODES:
            pair = [f["fits"][a+"_"+k+"_"+str(seed)] for a in BODIES]
            require(pair[0]["initial"] == pair[1]["initial"] and [r["n"] for r in pair] == [28539, 28539, 33787])
            for j, r in enumerate(pair):
                require(r["initial"] != r["final"] and r["trace"][-1]["step"] == r["steps"] == 1536)
                for row in r["trace"]:
                    small(row["suffix"]+mean(row["scale"])-row["joint"])
    for name, v in e["models"].items():
        require(v["error"] < 1.e-10)
        for k, d in v["stages"].items():
            require(len(d) == 4 and min(d) >= -1.e-12)
            small(mean(d)-v["means"][k])
    for name, x in e["average"].items():
        for k, v in x.items():
            small(mean(e["models"][name+"_"+str(i)]["means"][k] for i in SEEDS)-v)
            small(v-c["parts"]["all"]["average"][name][k])
    for k in ("full", "suffix"):
        n = c["counts"]["seen_"+k]["n"]
        require(n == b["overlap"][k]["count"] and c["counts"]["new_"+k]["n"]+n == b["n"] == 3868)
    for name, part in c["parts"].items():
        require(len(part["average"]) == 20 and c["counts"][name]["people"] == 4)
        for body, pairs in part["paired"].items():
            for other, diffs in pairs.items():
                for k, v in diffs.items():
                    small(part["average"][body+"_all"][k]-part["average"][other][k]-v["change"])
                    small(mean(v["dates"])-v["change"])
                    small(mean(v["seeds"])-v["change"])
                    require(v["higher"]+v["lower"] <= 4 and v["resampling"][0] <= v["resampling"][1])
    print("54 matched fits", max(r["error"] for r in e["models"].values()))


if __name__ == "__main__":
    verify()
