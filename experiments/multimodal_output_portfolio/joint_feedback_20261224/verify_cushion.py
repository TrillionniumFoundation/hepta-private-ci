"""Standard library check for robust losses, retained margins and paid execution."""
from math import isfinite
from statistics import mean
import sys

from verify_ewt import read
from verify_spoken import require, small, sources, moment
from verify_switching import flows, LIMIT


def check(row, rho):
    v, worst, top, robust = (row[k] for k in ("nominal", "worst", "largest_group", "robust"))
    require(len(v) == len(worst) == len(top) == len(robust) == 5)
    small(mean(row["people"])-v[0])
    small(max(row["people"])-top[0])
    for a, b, c, r in zip(v, worst, top, robust):
        require(a <= c+1.e-10 and c <= b+1.e-10)
        small((511*((1.-rho)*a+rho*c)+b)/512.-r)


def fixed():
    p = read("cushion-plans.json")
    sources(p)
    require(p["eps"] == 1./512. and p["n"] == 3868)
    for body, trial in p["schedules"].items():
        require(body in ("leak", "centered", "gru"))
        a, z = trial["first"], trial["second"]
        for k in ("0.0", "0.25", "1.0", "second"):
            row = z if k == "second" else a[k]
            if row is None:
                continue
            rate = .25 if k == "second" else float(k)
            for field in ("real", "deployed", "before_settlement"):
                check(row[field], rate)
            steps = row["trace"]
            require(row["iterations"] == len(steps) and len(steps) <= 240 and
                    row["dual_error"] < 1.e-7 and -1.e-9 <= row["upper"]-row["lower"] < p["tolerance"])
            small(steps[0][0]-row["tangent"])
            small(steps[-1][0]-row["lower"])
            require(all(y[0] >= x[0] and y[1] <= x[1] for x, y in zip(steps, steps[1:])))
            flows(row["continuous"], False, False)
            flows(row["q24"], False, True)
            for tag, price in (("real", "upper"), ("deployed", "executed")):
                unit = row[tag]
                require(max(unit["people"]) <= 0.)
                if k == "second":
                    small(row["floor"]+a["0.25"]["executed"]*.5)
                    require(row["floor"] > 0. and max(unit["robust"]) <= -row["floor"])
                    small(unit["robust"][0]-row[price])
                else:
                    require(row["floor"] is None)
                    small(max(unit["robust"])-row[price])
        require(a["0.0"]["lower"] <= a["0.25"]["upper"] and a["0.25"]["lower"] <= a["1.0"]["upper"])
        require(a["1.0"]["executed"] == 0.)
        require((z is not None) == (a["0.25"]["executed"] < -1.e-12) == (trial["decision"] == "adopt"))
        require(trial["q24"] == (z or a["0.25"])["q24"])
    return p["schedules"]


def verify(stage="dev"):
    plans = fixed()
    r = read(f"cushion-{stage}-live.json")
    earlier = read(f"switching-{stage}-scores.json")
    sources(r)
    sources(earlier)
    n = r["n"]
    require(r["stage"] == stage and r["debit"] == read("debit-build.json")["shared"] and
            r["receiver"] == read("circulate-build.json")["shared"] and n == earlier["n"] and
            len(r["models"]) == 9 and len(r["comparisons"]) == 9)
    for z in r["models"].values():
        require(z["calls"] == 16*n and z["moves"] == 84*n and 0 <= 2*z["changes"] <= z["moves"] and
                z["error"] < 1.e-8 and max(a-b for a, b in zip(z["bound"], LIMIT)) <= 0.)
    for k, old in earlier["scores"].items():
        require(old == r["scores"][k])
    for b, row in r["risk"].items():
        check(row, .25)
        require(len(row["people"]) == r["people"])
        fresh, base = [r["scores"][b+"_"+s] for s in ("cushion", "disabled")]
        require(all(isfinite(v) for v in fresh.values()))
        small(fresh["cost"]-base["cost"])
        small(fresh["production"]-base["production"])
        p = fresh["preference"]
        small((1.-p)*moment(fresh["ce"], .4, True)+p*moment(fresh["ce"], 2., True)-fresh["bounded"])
        for i, name in enumerate(("bounded", "text", "image", "energy", "motion")):
            small(fresh[name]-base[name]-row["nominal"][i])
        if stage == "dev":
            plan = plans[b]["second"] or plans[b]["first"]["0.25"]
            for name, values in row.items():
                require(max(abs(x-y) for x, y in zip(values, plan["deployed"][name], strict=True)) < 1.e-9)
    print(stage, n, "deliveries, charges, receipts", 36*n, 144*n, 756*n)


if __name__ == "__main__":
    verify(*sys.argv[1:])
