"""Check full-population fits, matched comparisons and HIA execution counts."""
import itertools
import numpy as np
from av_opt import ETA
from verify_extension import read, check, close, sha
import verify_extension as ev


def verify():
    bank, frozen, result, live = map(read, ("joint-dates-data", "joint-dates-freeze",
                                            "joint-dates-results", "joint-dates-live"))
    anchors = read("dates-results")["panels"]
    check(bank["parent"] == sha("dates-data.json") and bank["source"] == sha("joint_dates_data.py")
          and all(x["gram_error"] < 1.e-12 for x in bank["branches"].values()), "input")
    for file, h in frozen["sources"].items():
        check(sha(file) == h, "fit source")
    check(result["code"] == sha("joint_dates_eval.py") and result["training"] == sha("joint-dates-freeze.json")
          and result["prior"] == sha("dates-results.json"), "test source")
    check(live["record"] == sha("joint-dates-results.json") and live["code"] == sha("joint_dates_check.py")
          and live["stream"] == sha("joint_dates_live.py") and live["elf"] == read("debit-build")["shared"],
          "runtime")
    keys = ["_".join(t) for t in itertools.product(("leak", "hx"), ("fixed", "forward"),
                                                   ("prior", "ridge"), ("6101", "6102", "6103"))]
    check(set(frozen["models"]) == set(keys), "all fits")
    for key, f in frozen["models"].items():
        check(f["dimensions"] == 4931 and len(f["gradients"]) == 16 and f["replay"] < 1.e-10
              and min(f["gradients"]) > 0 and f["seconds"] > 0., "fit")
        last = f["history"]["16"]
        check(len(last["table"]) == 64 and min(last["changed"].values()) > 0
              and last["value"] > f["history"]["0"]["value"], "nontrivial")
        for v in f["history"].values():
            close(v["value"], np.mean([r["value"] for r in v["scores"].values()]), "joint")
    count = 0
    check(set(anchors) == set(result["groups"]) == set(live["results"]), "panels")
    for tag, group in result["groups"].items():
        n = group["rows"]
        count += n*len(keys)
        models = group["models"]
        check(set(models) == set(keys) == set(live["results"][tag]), "full roster")
        for t, v in group["tables"].items():
            close(v, anchors[tag]["policies"][t]["values"]["fixed"], "anchor")
        for k, row in models.items():
            close(-np.log(np.exp(-ETA*np.array(row["stages"])).mean())/ETA, row["ce"], "CE")
            check(row["peak"] <= 16.+1.e-10 and row["error"] < 1.e-10 and
                  min(np.diff(row["cost"])) >= -1.e-10 and min(row["losses"]) >= 0., "budget")
            q = live["results"][tag][k]
            close(abs(q["ce"]-row["ce"]), q["shift"], "change")
            check(q["shift"] <= q["score"]+1.e-10 and q["score"] < 1.e-5 and q["output"] < 1.e-6
                  and 0 <= q["moved"] <= n and q["max_q24"] <= 16, "bound on observed drift")
            if k.startswith("hx_forward_ridge"):
                for m in ("disconnect", "baseline"):
                    z = row[m]
                    close(row["ce"]-z["record"]["ce"], z["contrast"]["delta"], "intervention")
                    check(z["amount_change"] > 0, "influence")
                close(row["disconnect"]["first_change"], 0., "no past")
        for k, row in group["means"].items():
            for m, v in row.items():
                actual = np.mean([models[k+"_"+str(i)][m] for i in (6101, 6102, 6103)], 0)
                check(np.max(np.abs(actual-v)) < 1.e-11, "average")
        for kind, cohort in group["effects"].items():
            for seed, stats in cohort.items():
                a, b, c, d = (models[f"{body}_{risk}_{kind}_{seed}"]["ce"] for body in ("leak", "hx")
                              for risk in ("fixed", "forward"))
                for t, y in zip(("B-A", "D-C", "D-B", "C-A"), (b-a, d-c, d-b, c-a)):
                    close(y, stats[t]["delta"], "contrast")
                    check(stats[t]["win"]+stats[t]["loss"] <= group["actors"], "actor count")
                close(d-c-b+a, stats["interaction"], "interaction")
    check(count == result["plans"] == live["raw"] and live["stops"] == 4*count
          and live["extra"] == 2*4*4*len(keys) and live["calls"] == 10*(live["stops"]+live["extra"])
          and live["coordinates"] == 171*live["stops"], "debits")
    print(ev.count)


if __name__ == "__main__":
    verify()
