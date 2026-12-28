"""Public recheck of the filtered schedules, bounds, paired estimates and reported execution."""
from math import comb, exp, log, isfinite, floor
from itertools import product
from verify_ewt import read, sha
from verify_spoken import sources, require, small, inferred, moment

UNIT = 1 << 24
PRICE = (4, 8, 8, 16)


def validate(spec):
    # Reconstruct every calendar address independently of the optimizer.
    path = spec["x"]
    mode = spec["mode"]
    length = {"shared": 4, "initial": 8, "adaptive": 30}
    require(len(path) == length[mode])
    seen = set()
    dates = {}
    for leaf in range(16):
        selected = []
        for t in range(4):
            code = leaf >> (3-t)
            j = {"shared": t, "initial": 2*t+(leaf >> 3), "adaptive": 2**(t+1)-2+code}[mode]
            row = path[j]
            require(len(row) == 6 and row[4] == 0. and row[5] in (0., 1.))
            require(0. <= min(row) and max(row[:4]) <= row[5])
            seen.add(j)
            selected.append(row)
            if t:
                before = (t, code//2)
                require(dates.setdefault(before, row[5]) == row[5] <= selected[-2][5])
        require(selected[0][5] == 1. and sum(x[5] for x in selected) == spec["stops"][leaf]+1)
        for unit in (None, UNIT):
            q = [sum(x[k] if unit is None else floor(x[k]*unit) for x in selected) for k in range(4)]
            cap = 1.+1.e-10 if unit is None else UNIT
            require(max(q) <= cap and sum(x*p for x, p in zip(q, PRICE)) <= 15*cap)
    require(len(seen) == len(path))
    lo, hi = spec["lower"], spec["upper"]
    require(0. <= hi-lo < 1.e-8 and lo-1.e-10 <= spec["rounded"] < lo+1.e-6)
    if "trace" in spec["diagnostics"]:
        data = spec["diagnostics"]
        require(sum(v[2] for v in data["trace"]) == data["calls"] and data["residual"] <= 1.e-8)
        small(data["trace"][-1][0]-lo)
        small(data["trace"][-1][1]-hi)
        for a, b in zip(data["trace"], data["trace"][1:]):
            require(b[0]+1.e-9 >= a[0] and b[1] <= a[1]+1.e-10)


def inv(v, p):
    a, b = log((1.-p)/.4)-.4*v, log(p/2.)-2.*v
    return max(a, b)+log(1.+exp(-abs(a-b)))


def verify(stage="dev"):
    src = read("filtered-train.json")
    plans = read("filtered-plans.json")
    live = read("filtered-"+stage+"-live.json")
    data = read("filtered-"+stage+"-scores.json")
    for a in (src, plans, live, data):
        sources(a)
    require(live["elf"] == read("debit-build.json")["shared"])
    require(src["floor"] == 1./64. and min(src["counts"][-1]) > 0)
    require(all(sum(t) == 19412 for t in src["counts"]))
    require(data["n"] == live["n"] == read("spoken-"+stage+"-panel.json")["counts"]["paired"])
    models = data["models"]
    require(len(models) == 18 and len(data["pairs"]) == 23)
    count = paid = 0
    for body, options in plans["plans"].items():
        for name, row in options.items():
            validate(row)
            x = live["plans"][body]["controls"][name]
            require(x["deliveries"] == sum(x["receipts"]) == data["n"]*(4 if body in ("static", "latest") else 12))
            require(4*sum((j+1)*q for j, q in enumerate(x["receipts"])) == x["calls"])
            count += x["deliveries"]
            paid += x["calls"]
            require(x["gap"] < 1.e-8)
            z = models[body+"_"+name]
            require(all(isfinite(v) for v in z.values()))
            p = z["preference"]
            small(inv(z["exp_ce"], p)-z["exp_log"])
            small((1.-p)*moment(z["ce"], .4, True)+p*moment(z["ce"], 2., True)-z["bounded"])
            small(z["nll"]-src["scales"][0]*z["text"])
            small(z["production"]-sum(v*z["buy_"+k] for k, v in zip(("text", "image", "energy", "motion"), PRICE)))
            small(z["return"]+z["negative_return"])
            require(0 <= z["production"] <= 15.+1.e-10 and 0 < z["tail_share"] <= 1.+1.e-10)
            if stage == "dev":
                small(x["projected"]-row["rounded"])
                small(row["executable"]-z["ce" if row["kind"] == "risk" else "return"])
            small(x["projected"]-z["bounded" if row["kind"] == "risk" else "negative_return"])
    for v in data["pairs"]:
        a, b = models[v["candidate"]], models[v["reference"]]
        for k, z in v["paired"].items():
            small(z["pooled"]-(a[k]-b[k]))
            win, loss = z["above"], z["below"]
            require(win+loss <= data["people"] and z["p"] ==
              min(1., 2.*sum(comb(win+loss, j) for j in range(min(win, loss)+1))/2**(win+loss)))
        for laws in v["stress"].values():
            for k, z in laws.items():
                d, t = z["average"], z["worst"]
                small(d-(a[k]-b[k]))
                small(z["stress"]-(511.*d+t)/512.)
                if d > 0.:
                    require(z["radius"] is None)
                else:
                    small(z["radius"]-(1. if t <= 0. else -d/(t-d)))
    if stage == "dev":
        require(count == 649824 and paid == 6405408)
    print("filtered", stage, count, paid)


if __name__ == "__main__":
    verify()
