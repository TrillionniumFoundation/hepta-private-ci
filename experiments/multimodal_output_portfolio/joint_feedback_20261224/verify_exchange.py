"""Standard-library reader of matched training, physical receipts, attribution and contrasts."""
from itertools import product
from math import comb, isfinite
import sys
from native_circulate import metadata
from verify_ewt import read
from verify_filtered import inv, PRICE, UNIT
from verify_spoken import sources, small, require, moment
from verify_syntax import BODIES, SEEDS

ASSETS = ("text", "image", "energy", "motion")
ARMS, RISKS = ("schedule", "exchange", "free"), ("mean", "risk")


def training():
    earlier = read("syntax-fits.json")
    record = read("exchange-fits.json")
    sources(record)
    require(record["rows"] == 19412 and record["batch"] == 128 and record["steps"] == 1536 and
            record["stats"] == earlier["stats"] and record["design"] == read("filtered-train.json"))
    fits = record["fits"]
    require(len(fits) == len({v["final"] for v in fits.values()}) == 54)
    for body, arm, risk, seed in product(BODIES, ARMS, RISKS, SEEDS):
        ref = earlier["fits"][f"{body}_all_{seed}"]
        v = fits[f"{body}_{arm}_{risk}_{seed}"]
        require(v["n"] == ref["n"]+1143 and v["action"] == 1143 and ref["indices"] == v["indices"])
        other = "leak" if body == "centered" else body
        require(v["initial"] == fits[f"{other}_schedule_mean_{seed}"]["initial"] != v["final"])
        require([z["step"] for z in v["trace"]] == [1, 32, 128, 512, 1024, 1536])
        for row in v["trace"]:
            require(isfinite(row["grad"]) and isfinite(row["objective"]) and min(row["losses"]) >= 0.)
            require(min(row["price"]) >= 0 and max(row["price"]) <= 1.+1.e-10)
            if risk == "mean":
                small(row["objective"]+row["reward"])
        grid = v["schedule"]
        require(len(grid) == 4 and all(len(d) == 4 for d in grid))
        require(all(z >= 0 and z*UNIT/16 == int(z*UNIT/16) for line in grid for z in line))
        require(sum(map(sum, grid)) <= 15 and all(sum(r) <= c for r, c in zip(zip(*grid), PRICE)))
    return fits


def verify(stage="dev"):
    b = metadata()
    t = read("circulate-checks.json")
    sources(t)
    require(t["elf"] == b["shared"] and t["joint_accept"]+t["joint_reject"] == 70000 and
            t["cases"] == 500 and t["legal_and_boundary"] == 20480)
    run = read(f"exchange-{stage}-live.json")
    report = read(f"exchange-{stage}-scores.json")
    old = read(f"filtered-{stage}-scores.json")
    for r in (run, report, old):
        sources(r)
    require(run["debit"] == read("debit-build.json")["shared"] and run["circulate"] == b["shared"])
    n = run["n"]
    require(n == report["n"] == old["n"] == read(f"spoken-{stage}-panel.json")["counts"]["paired"])
    fit = training()
    require(set(run["results"]) == set(fit))
    debit = receivers = changed = 0
    max_error = 0.
    for k, unit in run["results"].items():
        arm = k.split("_")[1]
        modes = unit["counts"]
        require(set(modes) == ({"on"} if arm == "schedule" else {"on", "off"}))
        for name, a in modes.items():
            expect = 36*n if arm == "exchange" and name == "on" else 0
            require(a["receive"] == expect and a["debit"] == 16*n and 0 <= 2*a["changed"] <= expect)
            max_error = max(max_error, a["gap"])
            debit += a["debit"]
            receivers += a["receive"]
            changed += a["changed"]
    require(max_error < 1.e-8 and debit == 1440*n and receivers == 648*n and changed > 0)
    models = report["scores"]
    require(len(models) == 33 and len(report["attribution"]) == 12 and len(report["comparisons"]) == 63)
    scale = read("filtered-train.json")["scales"][0]
    for key, z in models.items():
        if key.endswith("_adaptive"):
            require(z == old["models"][key])
            continue
        p = z["preference"]
        small(inv(z["exp_ce"], p)-z["exp_log"])
        small((1.-p)*moment(z["ce"], .4, True)+p*moment(z["ce"], 2., True)-z["bounded"])
        small(z["nll"]-z["text"]*scale)
        small(z["production"]-sum(c*z["buy_"+a] for a, c in zip(ASSETS, PRICE)))
        small(z["return"]+z["negative_return"])
        small(z["stop"]-2.5)
        require(all(isfinite(v) for v in z.values()) and all(0 <= z["buy_"+a] <= 1.+1.e-10 for a in ASSETS))
        require(0 <= z["production"] <= 15.+1.e-10)
    margins = read(f"exchange-{stage}-margins.json")
    sources(margins)
    require(margins["n"] == n and len(margins["models"]) == 18)
    for k, unit in report["attribution"].items():
        on, off = models[k], models[k+"_off"]
        if "_exchange_" in k:
            small(on["cost"]-off["cost"])
            small(on["production"]-off["production"])
            for seed in SEEDS:
                name = f"{k}_{seed}"
                ledger = margins["models"][name]
                require(ledger["terminal"] == ledger["daily"] == 0 and ledger["gap"] < 1.e-13)
                q = ledger["share"]
                base = fit[name]["schedule"]
                for t in range(4):
                    for j, c in enumerate(PRICE):
                        small(q["off"][t][j]-sum(r[j] for r in base[:t+1])/c)
                        if t == 3:
                            small(q["on"][t][j]-q["off"][t][j])
                    small(sum((q["on"][t][j]-q["off"][t][j])*c for j, c in enumerate(PRICE)))
            for mode, item in (("on", on), ("off", off)):
                for j, asset in enumerate(ASSETS):
                    total = sum(r[j] for i in SEEDS for r in margins["models"][f"{k}_{i}"]["share"][mode])
                    small(item["buy_"+asset]-total/(4.*len(SEEDS)))
        small(sum(map(sum, unit["contribution"]))-unit["linear"])
        small(unit["linear"]-unit["penalty"]-unit["improvement"])
        small(off["bounded"]-on["bounded"]-unit["improvement"])
        require(unit["penalty"] >= -1.e-9 and 0. <= unit["changed"] <= 1.+1.e-12)
    for row in report["comparisons"]:
        a, z = models[row["candidate"]], models[row["reference"]]
        for k, delta in row["pooled"].items():
            small(delta-(a[k]-z[k]))
        i, j = row["above"], row["below"]
        require(i+j <= report["speakers"] and row["p"] ==
            min(1., 2*sum(comb(i+j, k) for k in range(min(i, j)+1))/2**(i+j)))
    for arm, key in product(ARMS, ("ce", "return", "exp_ce", "nll")):
        a, g, c, d = [models[f"{body}_{arm}_{risk}"][key] for body, risk in product(BODIES[:2], RISKS)]
        effect = report["interactions"][arm+"_"+key]
        small(effect["ba"]-(g-a))
        small(effect["dc"]-(d-c))
        small(effect["db"]-(d-g))
        small(effect["interaction"]-(d-c-g+a))
    print(stage, n, "deliveries, debit, receivers, nonzero exchanges", 360*n, debit, receivers, changed,
          "gap", max_error)


if __name__ == "__main__":
    verify(*sys.argv[1:])
