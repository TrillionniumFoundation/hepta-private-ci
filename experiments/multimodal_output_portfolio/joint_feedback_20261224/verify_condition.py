"""Public consistency checks for scaling, table starts, crossed trajectories and debits."""
import itertools
import numpy as np
import verify_extension as ev
from verify_extension import check, close, read, sha
from av_opt import ETA


def verify():
    fit = read("condition-freeze")
    raw = read("joint-dates-freeze")
    out, live = map(read, ("condition-results", "condition-live"))
    for section in (live, fit):
        for k, h in section["sources"].items():
            check(sha(k) == h, "binding")
    check(out["training"] == sha("condition-freeze.json") and out["code"] == sha("condition_eval.py")
          and out["score"] == sha("joint_dates_eval.py") and out["original"] == sha("joint-dates-results.json")
          and live["elf"] == read("debit-build")["shared"], "sources")
    seeds = ["6101", "6102", "6103"]
    levels = list(itertools.product(("raw", "scaled"), ("flat", "table"), ("leak", "hx"),
                                    ("fixed", "forward"), seeds))
    keys = {"_".join(z) for z in levels}
    check(len(keys) == 48 and set(fit["models"]) == keys, "paired design")
    for mode, start, body, risk, seed in levels:
        name = "_".join((mode, start, body, risk, seed))
        r = fit["models"][name]
        check(r["stats"] == fit["models"][f"raw_flat_{body}_fixed_{seed}"]["stats"]
              and r["stats"]["min"] > 0 and r["replay"] < 1.e-10, "shared calibration")
        check(r["dimensions"] == 4931 and len(r["gradients"]) == 48 and min(r["gradients"]) > 0.
              and len(r["table"]) == 64 and r["seconds"] > 0., "train")
        if (mode, start) == ("raw", "flat"):
            old = raw["models"][f"{body}_{risk}_ridge_{seed}"]
            close(r["paired"], 0., "replay")
            for step in ("0", "16"):
                close(r["history"][step]["value"], old["history"][step]["value"], "joint reference")
        for z in r["history"].values():
            close(z["value"], np.mean([w["value"] for w in z["scores"].values()]), "calibration")
    paths = 0
    for group, d in out["groups"].items():
        check(set(d["models"]) == keys == set(live["panels"][group]), "all policies")
        paths += len(keys)*d["n"]
        for k, v in d["models"].items():
            close(v["ce"], -np.log(np.exp(-ETA*np.array(v["stages"])).mean())/ETA, "date CE")
            check(v["peak"] <= 16.+1.e-10 and v["error"] < 1.e-10 and min(v["losses"]) >= 0., "feasible")
            z = live["panels"][group][k]
            close(z["delta"], z["ce"]-v["ce"], "feedback")
            close(z["max_stage"], np.max(np.abs(np.array(z["stages"])-v["stages"])), "stages")
            check(abs(z["delta"]) <= z["max_stage"]+1.e-11 and 0 <= z["moved"] <= d["n"], "CE shift")
        for k, row in d["means"].items():
            for m, value in row.items():
                expected = np.mean([d["models"][k+"_"+s][m] for s in seeds], 0)
                check(np.max(np.abs(expected-value)) < 1.e-10, "averages")
        for seed in seeds:
            r = d["differences"][seed]
            def ce(key):
                return d["models"][key+"_"+seed]["ce"]
            for k, changes in r["contrasts"].items():
                a, b, c, e = (ce(tag+"_"+k) for tag in ("raw_flat", "raw_table",
                                                        "scaled_flat", "scaled_table"))
                for m, t in (("scale", c-a), ("start", e-c), ("both", e-a), ("table", b-a)):
                    close(changes[m]["delta"], t, "effect")
            a, b, c, e = (ce(f"scaled_table_{body}_{risk}") for body in ("leak", "hx")
                          for risk in ("fixed", "forward"))
            for key, t in (("B-A", b-a), ("D-C", e-c), ("D-B", e-b), ("C-A", c-a)):
                close(r["factorial"][key]["delta"], t, "factor")
            close(r["factorial"]["interaction"], e-c-b+a, "interaction")
            swap = d["crossed"][seed]
            close(swap["delta"]["ce"]["total"], e-b, "shadow total")
            for value, row in swap["delta"].items():
                a, b, c, e = (swap["grid"][u+"_"+v][value] for u in ("leak", "hx") for v in ("leak", "hx"))
                close(row["content"], (c-a+e-b)/2., "proposal")
                close(row["amount"], (b-a+e-c)/2., "amount")
                close(row["interaction"], e-b-c+a, "interaction")
                close(row["content"]+row["amount"], e-a, "efficiency")
    check(paths == live["rows"] == out["rows"] and live["stops"] == 4*paths
          and live["extra"] == 2*4*len(keys) and live["calls"] == paths*40+16*live["extra"], "counts")
    print(ev.count)


if __name__ == "__main__":
    verify()
