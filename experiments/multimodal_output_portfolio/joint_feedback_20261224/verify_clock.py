"""Check bounds and evaluation readbacks for all unknown-horizon problems."""
import numpy as np

from clock_opt import choices, OBJECTIVES, induced, at_clock, BASE
from verify_extension import check, close, sha, read
import verify_extension as ev


def verify():
    train, out = read("clock-freeze"), read("clock-results")
    check(train["parent"] == sha("dates-freeze.json") and out["prior"] == sha("dates-results.json")
          and out["freeze"] == sha("clock-freeze.json") and out["code"] == sha("clock_eval.py"),
          "bindings")
    for path, digest in train["source"].items():
        check(sha(path) == digest, "sources")
    check(len(train["models"]) == 18 and set(train["models"]) == set(dict(choices())), "grid")
    for key, item in train["models"].items():
        known = np.array([r["value"] for r in item["known"]])
        err = max(r["gap"] for r in item["known"])
        check(len(known) == 4 and 0 <= err < 5.44e-8 and set(item["baselines"]) == set(BASE), "oracle")
        for goal in OBJECTIVES:
            r = item["robust"][goal]
            target = known if goal == "regret" else np.max(list(item["baselines"].values()), 0)
            check(abs(target-r["target"]).max() < 1.e-12, "targets")
            v, lam = np.array(r["ce"]), np.array(r["prices"])
            close(r["value"], min(v-target), "active cell")
            close(r["gap"], r["slope"]+r["smooth"]+r["exposure"], "support")
            close(r["lower"], r["value"]-(err if goal == "regret" else 0.), "lower")
            close(r["upper"], r["value"]+r["gap"], "upper")
            check(0 <= r["gap"] < 6.27e-7 and r["upper"] < 0., "infeasible dominance")
            check(lam.min() >= 0. and abs(lam.sum()-1.) < 1.e-11 and
                  abs(induced(lam, v)-r["law"]).max() < 1.e-11, "clock")
            close(lam @ (v-target)-r["value"], r["exposure"], "slack")
            close(at_clock(v, np.array(r["law"])), r["induced"], "generated law")
            close(r["response"]["value"]-r["induced"], r["improvement"], "response")
            check(-r["response"]["gap"]-1.e-10 <= r["improvement"] <=
                  r["slope"]+r["smooth"]+1.e-10 and abs(r["improvement"]) < 7.03e-9, "best response")
    for panel, d in out["panels"].items():
        tag = d["calibration"]
        best = np.max([d["reference"][k] for k in BASE], 0)
        check(len(d["tables"]) == 9 and abs(best-d["best_reference"]).max() < 1.e-12, "reference")
        for k, choiceset in d["tables"].items():
            check(k.startswith(tag+"_") and len(choiceset) == 8, "controls")
            oracles = np.array([choiceset["end"+str(t)]["stages"][t] for t in range(4)])
            for r in choiceset.values():
                check(r["peak"] <= 16.+1.e-10 and r["direct"] < 1.e-10 and
                      abs(np.mean(r["by_date"], 0)-r["loss"]).max() < 1.e-11, "loss and budget")
                close(at_clock(np.array(r["stages"]), np.full(4, .25)), r["values"]["fixed"], "CE")
            for goal in OBJECTIVES:
                r = choiceset[goal]
                v = np.array(r["stages"])
                close((v-best).min(), r["worst_margin"], "margin")
                close((oracles-v).max(), r["worst_regret"], "regret")
                p = np.array(train["models"][k]["robust"][goal]["law"])
                close(at_clock(v, p), r["induced"], "transfer")
                other = np.array(choiceset[goal+"_response"]["stages"])
                close(at_clock(other, p)-r["induced"], r["induced_difference"], "transfer gap")
            check(choiceset["protect"]["worst_margin"] < 0., "outer protection")


if __name__ == "__main__":
    verify()
    print(ev.count)
