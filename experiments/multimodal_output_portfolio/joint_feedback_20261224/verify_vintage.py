"""Verify the integer converse, measured norm bounds and common-cost CE ordering."""
from math import isfinite
from verify_filtered import inv
from verify_ewt import read
from verify_spoken import sources, small, require, moment
from vintage import plans, exhaustive, RATIO, UNIT, PRICES


def verify():
    design = plans()
    design["enumerated"] = exhaustive()
    require(design == read("vintage-plans.json"))
    data = read("vintage-dev.json")
    sources(data)
    ref = read("exchange-fits.json")
    require(data["parameters"] == [ref["fits"][f"centered_exchange_risk_{seed}"]["final"]
                                   for seed in (6101, 6102, 6103)])
    require(data["elf"] == read("debit-build.json")["shared"] and data["n"] == 3868 and data["full_law"] == 32)
    require(data["snapshots"] == data["n"]*3*7*4*4 and data["debit"] == 4*data["snapshots"])
    for label, opt in design["optima"].items():
        require(opt["budget"] <= 15*UNIT < opt["next_budget"])
        require(opt["threshold"] == min(n*w for n, w in zip(opt["size"], opt["weight"])))
        for a, b in zip(opt["size"], opt["weight"]):
            require((a-1)*b < opt["threshold"] <= a*b)
    reports = data["reports"]
    require(set(reports) == set(design["orders"]))
    for name, result in reports.items():
        s, p = result["metrics"], data["preference"]
        require(all(isfinite(v) for v in s.values()))
        small(inv(s["exp_ce"], p)-s["exp_log"])
        small((1.-p)*moment(s["ce"], .4, True)+p*moment(s["ce"], 2., True)-s["bounded"])
        purchases = design["orders"][name]
        production = sum(v*c*(4-i) for row in purchases for i, date in enumerate(row)
                         for v, c in zip(date, PRICES))/(16*UNIT)
        small((production/16.+1.75/4.)/256.-s["cost"])
        spec = design["optima"]["capital" if name in RATIO else name]
        r = RATIO.get(name, 64)/64.
        for j, matrix in enumerate(result["operators"], 1):
            require(matrix["ranks"] == [j if r else 1]*4)
            for k, n in enumerate(spec["size"]):
                sigma = n/UNIT*(63./64. if k == 0 else 1.)
                factor = ((1.+3*r*r)/4.)**.5 if j == 1 else r
                small(sigma*factor-matrix["singular"][k])
        for label, h, width in (("joint_law", 0, 0), ("target_mass", 0, 1), ("image", 1, 64),
                                ("energy", 2, 16), ("motion", 3, 64)):
            norm = max(z["norms"][h] for z in result["operators"])
            for key in ("exact", "q8", "q16", "q24"):
                entry = result["reconstruction"][label][key]
                bits = 0 if key == "exact" else int(key[1:])
                bound = norm*.5/2**bits if bits else 0.
                small(entry["noise_bound"]-bound)
                if width:
                    require(entry["size"] == 10*width*3868*3)
                require(0 <= entry["outside"] <= entry["size"] and 0 <= entry["rmse"] <= entry["maximum"]+1.e-12)
                if r:
                    require(entry["maximum"] <= bound+1.e-10)
    for earlier, later in zip(list(RATIO), list(RATIO)[1:]):
        a, b = reports[earlier]["metrics"], reports[later]["metrics"]
        small(a["cost"]-b["cost"])
        for key in ("ce", "reward", "exp_ce"):
            require(a[key]+1.e-10 >= b[key])
    print("optimal designs", data["n"], data["snapshots"], data["debit"])


if __name__ == "__main__":
    verify()
