"""Check matched training, live balances, signal precision and contrasts without torch."""
from itertools import product
from math import comb, isfinite
from statistics import median
import sys

from verify_ewt import read
from verify_exchange import RISKS, SEEDS, ASSETS, training as baseline
from verify_filtered import PRICE, inv
from verify_spoken import sources, require, small, moment

CODES = ("q", "qlocal", "qstatic", "z", "tanh")


def training():
    reference = baseline()
    data = read("boundary-fits.json")
    sources(data)
    require(data["n"] == 19412 and data["batch"] == 128 and data["steps"] == 1536)
    operator = data["operator"]
    require(operator["commit"] == "c8a3083e094e259708655f904976b17ca18d6b80" and len(operator["files"]) == 7)
    runs = data["fits"]
    require(len(runs) == len(set(r["final"] for r in runs.values())) == 30)
    for body, risk, seed in product(CODES, RISKS, SEEDS):
        r = runs[f"{body}_{risk}_{seed}"]
        ref = reference[f"leak_exchange_{risk}_{seed}"]
        require(r["n"] == ref["n"] and r["initial"] == ref["initial"] != r["final"] and
                r["indices"] == ref["indices"] and r["cpu"] > 0 and r["seconds"] > 0)
        if seed == SEEDS[0]:
            require(data["baseline"][risk] == ref["trace"][:2])
        require([s["step"] for s in r["trace"]] == [s["step"] for s in ref["trace"]])
        for z in r["trace"]:
            require(isfinite(z["grad"]) and isfinite(z["objective"]) and min(z["losses"]) >= 0.)
            require(0 <= min(z["price"]) and max(z["price"]) <= 1.+1.e-10)
            if risk == "mean":
                small(z["objective"]+z["reward"])
    return runs


def root(v, p):
    return (1.-p)*moment(v, .4, True)+p*moment(v, 2., True)


def precision(scores):
    r = read("boundary-precision.json")
    sources(r)
    p = r["preference"]
    require(r["stage"] == "dev" and r["n"] == scores["n"] and len(r["results"]) == 6)
    for risk in RISKS:
        for i, seed in enumerate(SEEDS):
            run = r["results"][f"q_{risk}_{seed}"]
            small(run["full"]["ce"]-scores["seeds"]["q_"+risk][i])
            for key, tol in zip(("full", "fp32", "fp16", "bf16"), (1.e-8, 2.e-6, .01, .08)):
                z = run[key]
                m, e = z["metrics"], z["maximum"]
                small(root(z["ce"], p)-m["bounded"])
                small(m["fraction"]*16.-m["per_path"])
                require(0. <= m["fraction"] <= m["path_fraction"] <= 1.+1.e-10 and
                        e["formula"] < 1.e-6 and e["inverted"] < tol and m["inverse_mse"] >= 0.)
                if key == "full":
                    require(m["fraction"] == e["reward"] == e["message"] == 0.)


def verify(stage="dev"):
    fit = training()
    report = read(f"boundary-{stage}-scores.json")
    run = read(f"boundary-{stage}-live.json")
    ref = read(f"exchange-{stage}-scores.json")
    for item in run, report, ref:
        sources(item)
    n = run["n"]
    require(run["stage"] == report["stage"] == stage and n == report["n"] == ref["n"] and
            n == read(f"spoken-{stage}-panel.json")["counts"]["paired"])
    require(run["debit"] == read("debit-build.json")["shared"] and
            run["receiver"] == read("circulate-build.json")["shared"])
    require(set(run["fits"]) == set(fit))
    charges = receivers = 0
    for item in run["fits"].values():
        for mode, a in item["counts"].items():
            expect = 36*n if mode == "on" else 0
            require(a["gap"] < 1.e-8 and a["receive"] == expect and
                    a["debit"] == 16*n and 0 <= 2*a["changed"] <= expect)
            charges += a["debit"]
            receivers += a["receive"]
    require(charges == 960*n and receivers == 1080*n)
    z = report["scores"]
    require(len(z) == 32 and len(report["contrasts"]) == 29)
    for body, risk in product((*CODES, "leak", "centered", "gru"), RISKS):
        name = f"{body}_{risk}"
        if body in CODES:
            small(report["costs"][name]-median(fit[f"{name}_{i}"]["cpu"] for i in SEEDS))
        a, b = z[name], z[name+"_off"]
        small(a["cost"]-b["cost"])
        small(a["production"]-b["production"])
        q = report["alignment"][name]
        require(q["penalty"] > -1.e-9)
        small(q["linear"]-q["penalty"]-(b["bounded"]-a["bounded"]))
        for end in ("", "_off"):
            v = z[name+end]
            if body not in CODES:
                require(v == ref["scores"][f"{body}_exchange_{risk}{end}"])
            x = v["preference"]
            small(inv(v["exp_ce"], x)-v["exp_log"])
            small(root(v["ce"], x)-v["bounded"])
            parts = report["seeds"][name+end]
            require(len(parts) == 3)
            small(sum(root(i, x) for i in parts)/3.-v["bounded"])
            small(v["production"]-sum(v["buy_"+k]*c for k, c in zip(ASSETS, PRICE)))
    for item in report["contrasts"]:
        a, b = z[item["candidate"]], z[item["reference"]]
        for k, delta in item["pooled"].items():
            small(a[k]-b[k]-delta)
        i, j = item["above"], item["below"]
        require(i+j <= report["subjects"] and item["p"] ==
                min(1., 2*sum(comb(i+j, h) for h in range(min(i, j)+1))/2**(i+j)))
    if stage == "dev":
        precision(report)
    print(stage, "n, deliveries, charges, receivers", n, n*60*4, charges, receivers)


if __name__ == "__main__":
    verify(*sys.argv[1:])
