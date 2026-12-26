"""Verify support repairs, actor floors, transfer and the independent original-policy controls."""
import numpy as np
import verify_extension as ev
from reserve_opt import tasks
from verify_extension import check, close, read, sha


def verify():
    fit = read("reserve-freeze")
    previous = read("bank-freeze")["models"]
    raw = read("bank-results")["groups"]
    result, live = read("reserve-results"), read("reserve-live")
    for obj in (fit["inputs"], result["sources"], live["sources"]):
        for name, h in obj.items():
            check(sha(name) == h, "binding")
    check(set(fit["models"]) == set(dict(tasks())), "models")
    for k, spec in tasks():
        subset, anchor, mode, criterion = spec
        v = fit["models"][k]
        init = v["initial"]
        check(v["value"] >= init["value"]-1.e-11 and init["hold"] <= v["upper"]+1.e-10
              and init["error"] < 1.e-10 and v["error"] < 1.e-10, "primal")
        close(v["value"], v[criterion], "calibration")
        close(init["value"], init[criterion], "initial")
        check(len(v["table"]) == 64 and 0. <= min(v["retention"])
              and max(v["retention"]) <= 1.+1.e-10, "multipliers")
        high = init["value"]+init["gap"]
        low = init["value"]
        for row in v["passes"]:
            price = row["support"]
            close(price["gap"], price["actor"]+price["head"]+price["linear"], "repriced")
            check(price["drift"] < 1.e-10 and abs(price["residual"]) < 1.e-8
                  and min(price["actor"], price["head"], price["linear"]) >= -1.e-10, "price")
            high = min(high, price["value"]+price["gap"])
            low = max(low, price["value"])
        close(high, v["upper"], "upper")
        close(low, v["value"], "feasible")
        close(v["upper"]-v["value"], v["gap"], "gap")
        if criterion == "floor":
            close(init["hold"], 0., "reference")
            check(v["gap"] < 1.e-8 and v["value"] > 0., "calibration floor")
        else:
            p = previous[f"{subset}_{criterion}_{mode}_RLH"]
            check(v["upper"] >= p["value"]-1.e-10 and v["gap"] < 1.e-6, "containment")
        if mode == "feedback":
            check(v["upper"] >= fit["models"][k.replace("feedback", "single")]["value"]-1.e-10,
                  "shared included")
    expected = {k.split("_", 1)[1] for k, _ in tasks()}
    for group, d in result["groups"].items():
        check(set(d["policies"]) == expected and d["people"] == 27 and d["rows"] == raw[group]["rows"],
              "roster")
        for k, v in d["anchors"].items():
            if k in ("L", "H"):
                label = "original_"+k
            else:
                _, mode, kind = k.split("_")
                label = kind+"_"+mode+"_RLH"
            close(v["ce"], raw[group]["models"][label]["ce"], "reference match")
        for name, model in d["policies"].items():
            anchor, mode, objective = name.split("_")
            similar = "bank_"+mode+"_"+("fixed" if objective == "fixed" else "forward")
            for field, key in (("reference", anchor), ("portfolio", similar)):
                z = model[field]
                close(model["ce"]-d["anchors"][key]["ce"], z["delta"], "difference")
                check(z["simultaneous"] <= z["win"] and z["loss"]+z["win"] <= 27
                      and z["floor"]-1.e-10 <= z["delta"] <= z["best"]+1.e-10, "actor bounds")
            if mode == "feedback":
                close(model["ce"]-d["policies"][name.replace("feedback", "single")]["ce"],
                      model["shared"]["delta"], "information")
            check(model["peak"] <= 16.+1.e-10 and min(model["losses"]) >= 0., "units")
    check(set(live["models"]) == expected and live["elf"] == read("debit-build")["shared"], "native")
    check(live["rows"] == len(expected)*result["groups"]["all"]["rows"]
          and live["stops"] == 4*live["rows"] and live["calls"] == 10*live["stops"]
          and live["coordinates"] == 171*live["stops"], "counts")
    for tag, row in live["models"].items():
        close(row["ce"]-result["groups"]["all"]["policies"][tag]["ce"], row["delta"], "integer")
        check(row["output"] < 1.e-10 and row["lower"] >= 0 and abs(row["delta"]) <= 1.e-10+
              max(result["groups"][k]["deployment"][tag]["rounding"] for k in ("ordinary", "script")),
              "native replay")
    print(ev.count)


if __name__ == "__main__":
    verify()
