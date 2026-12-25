"""Public flow, LP bracket, margin, pricing and reweighting checks."""
from math import comb, isfinite
from statistics import mean
import sys
from verify_filtered import inv, UNIT
from verify_spoken import read, require, small, sources, moment

MODES = ("shared", "adaptive", "protected")
LIMIT = (1., 4./3., 14./9., 0.)


def flows(flat, shared, integer):
    require(len(flat) == 64 and min(flat) >= 0 and
            (not integer or all(type(x) is int for x in flat)))
    unit = UNIT if integer else 1.
    eq = {}
    for h in range(8):
        data = flat[8*h:8*h+8]
        small(sum(data)-unit)
        for t in (1, 2, 3):
            size = 8 >> t
            for k in range(1 << t):
                value = sum(data[k*size:(k+1)*size])
                key = (0 if shared else h//size, t, k)
                small(eq.setdefault(key, value)-value)


def check_fixed():
    p = read("switching-plans.json")
    b = read("switching-bounds.json")
    for r in (p, b):
        sources(r)
    require(b["lot"] == 16./UNIT and b["error"] == list(LIMIT) and p["eps"] == 1./512.)
    for body, models in p["schedules"].items():
        for mode in MODES:
            r = models[mode]
            flows(r["continuous"], mode == "shared", False)
            flows(r["q24"], mode == "shared", True)
            require(-1.e-10 <= r["upper"]-r["lower"] < 2.e-8 and r["dual_error"] < 1.e-7)
            lab = "robust" if mode == "protected" else "nominal"
            small(r["upper"]-r["raw"][lab][0])
            small(r["value"]-r["actual"][lab][0])
            require(r["value"] <= 0. and max(a-z for a, z in zip(r["actual"]["rounding"], LIMIT)) <= 0.)
            if lab == "robust":
                for obj in ("actual", "raw"):
                    require(max(r[obj]["robust"][1:]+r[obj]["people"]) <= 0.)
            seq = [a[0] for a in r["trace"]]
            require(seq == sorted(seq) and seq[-1] == r["lower"])
            y = b["results"][body][mode]
            require(y["support_gap"] < 1.e-8 and y["dual_error"] < 1.e-7 and
                    y["cuts"] == sorted(y["cuts"]) and y["cuts"][-1] == y["lower"])
            small(y["upper"]-r["value"])
            small(y["gap"]-(y["upper"]-y["lower"]))
            require(-1.e-10 <= y["gap"] < 8.e-6)
    return p


def verify(stage="dev"):
    fixed = check_fixed()
    live = read(f"switching-{stage}-live.json")
    result = read(f"switching-{stage}-scores.json")
    base = read(f"exchange-{stage}-scores.json")
    for t in (live, result, base):
        sources(t)
    n = live["n"]
    require(result["n"] == n == base["n"] and len(live["models"]) == 9)
    require(live["receiver"] == read("circulate-build.json")["shared"] and
            live["debit"] == read("debit-build.json")["shared"])
    top = paid = moves = nonzero = 0
    for row in live["models"].values():
        require(row["endpoints"] < 1.e-8 and set(row["models"]) == set(MODES))
        for item in row["models"].values():
            require(item["calls"] == 16*n and item["moves"] == 84*n and
                    0 <= 2*item["changed"] <= item["moves"])
            require(max(a-b for a, b in zip(item["bound"], LIMIT)) <= 0.)
            top = max(top, item["discrepancy"])
            paid += item["calls"]
            moves += item["moves"]
            nonzero += item["changed"]
    require(top < 1.e-8 and len(result["scores"]) == 15)
    for key, s in result["scores"].items():
        body, mode = key.split("_")
        p = s["preference"]
        require(all(isfinite(x) for x in s.values()))
        small(inv(s["exp_ce"], p)-s["exp_log"])
        small((1.-p)*moment(s["ce"], .4, True)+p*moment(s["ce"], 2., True)-s["bounded"])
        if mode in ("enabled", "disabled"):
            other = base["scores"][body+"_exchange_risk"+("_off" if mode == "disabled" else "")]
            for metric in s:
                small(s[metric]-other[metric])
        ref = result["scores"][body+"_disabled"]
        small(s["production"]-ref["production"])
        small(s["cost"]-ref["cost"])
        e = result["effects"][key]
        for i, name in enumerate(("bounded", "text", "image", "energy", "motion")):
            small(e["nominal"][i]-(s[name]-ref[name]))
            small(e["robust"][i]-(511.*e["nominal"][i]+e["worst"][i])/512.)
            require(e["nominal"][i] <= e["worst"][i]+1.e-11)
        small(mean(e["people"])-e["nominal"][0])
        require(e["feasible"] == (max(e["robust"][1:]+e["people"]) <= 0.))
        if stage == "dev" and mode in MODES:
            target = fixed["schedules"][body][mode]["actual"]
            for k in ("nominal", "robust", "worst", "people"):
                require(len(e[k]) == len(target[k]) and max(abs(a-b) for a, b in zip(e[k], target[k])) < 1.e-9)
            if mode == "protected":
                require(e["feasible"] and e["robust"][0] <= 0.)
    for row in result["contrasts"]:
        a, b = result["scores"][row["candidate"]], result["scores"][row["reference"]]
        for k, v in row["pooled"].items():
            small(v-(a[k]-b[k]))
        i, j = row["above"], row["below"]
        require(i+j <= result["people"] and row["p"] ==
                min(1., 2*sum(comb(i+j, k) for k in range(min(i, j)+1))/2**(i+j)))
    print(stage, n, 27*4*n, paid, moves, nonzero, top)


if __name__ == "__main__":
    verify(*sys.argv[1:])
