"""Check the released capital shares, support inequalities, time decomposition and execution."""
import numpy as np
import verify_extension as ev
from verify_extension import check, close, read, sha
from cross_mix import ORDER


def verify():
    fits = read("cross-actor-freeze")
    capital = read("cross-mix-freeze")
    proof = read("cross-direction")
    report, live = read("cross-actor-results"), read("cross-actor-live")
    initial = read("reserve-results")["groups"]
    check(len(fits["models"]) == 24 and len(capital["models"]) == 16
          and list(ORDER) == capital["order"], "design")
    for section in (fits, capital, proof, report, live):
        for k, h in section["sources"].items():
            check(sha(k) == h, "source")
    for k, r in fits["models"].items():
        check(len(r["tables"]) == r["folds"] == 8 and all(len(v) == 64 for v in r["tables"]), "folds")
        check(0. <= r["peak"] <= r["start_peak"]+1.e-10 and r["seconds"] > 0., "refits")
    for key, r in capital["models"].items():
        for row in (r, r["direction"]):
            close(max(0., row["upper"]-row["value"]), row["gap"], "price")
            check(len(row["x"]) == 7 and min(row["x"]) >= 0 and row["gap"] < 1.e-8, "capital")
            close(sum(row["x"]), 1., "mass")
        check(r["direction"]["upper"]+r["initial"] >= r["value"]-1.e-10
              and r["value"] >= r["initial"]-1.e-10 and r["check"] < 1.e-10, "concavity")
        if key.endswith("_excluded_floor"):
            s = proof["arms"][key]
            close(s["update"], 1.-r["x"][0], "nontrivial share")
            close(s["update"]*s["bound"]["upper"], s["guard"], "switch cost")
            close(r["direction"]["upper"], max(0., s["bound"]["upper"]), "switch bound")
            check(r["ties"] == 0 and s["guard"] >= s["gain"]-1.e-10 and
                  s["bound"]["upper"] <= s["single_actor"]+1.e-10, "nonzero switch")
    for section in (capital["diagnostics"], report["history"]):
        for k, r in section.items():
            values = r["values"]
            for kind, z in r["gains"].items():
                close(values["feedback_"+kind]-values["single_"+kind], z["delta"], "action")
                close(sum(z["by_date"]), z["delta"], "time")
                close(sum(x["total"] for x in z["parts"].values()), z["delta"], "support")
                check(np.max(abs(np.sum([u["by_date"] for u in z["parts"].values()], 0)
                                 -z["by_date"])) < 1.e-10, "cells")
    for name, panel in report["groups"].items():
        check(len(panel["policies"]) == 8 and panel["people"] == 27, "outer")
        raw = initial[name]
        for tag, row in panel["policies"].items():
            anchor, _, method, obj = tag.split("_")
            close(row["ce"]-raw["anchors"][anchor]["ce"], row["base"]["delta"], "original")
            for measure, part in (("shared", "single"), ("feedback", "feedback")):
                old = raw["policies"][f"{anchor}_{part}_{obj}"]["ce"]
                close(row["ce"]-old, row[measure]["delta"], "scheme")
            if method == "excluded":
                ref = panel["policies"][tag.replace("excluded", "reused")]
                close(row["ce"]-ref["ce"], row["reused"]["delta"], "refits")
            check(row["base"]["simultaneous"] <= row["base"]["win"] <= 27-row["base"]["loss"]
                  and row["peak"] <= 16.+1.e-10, "admission")
            if name != "all":
                check(panel["trace"][tag]["error"] < 1.e-10, "one-table compilation")
    check(live["rows"] == 8*report["groups"]["all"]["rows"]
          and live["stops"] == 4*live["rows"] and live["calls"] == 10*live["stops"]
          and live["coordinates"] == live["stops"]*171 and live["elf"] == read("debit-build")["shared"],
          "native")
    for k, r in live["models"].items():
        close(r["ce"]-report["groups"]["all"]["policies"][k]["ce"], r["delta"], "CE")
        check(r["lower"] >= 0 and r["output"] < 1.e-10 and abs(r["delta"]) <= 1.e-10+
              max(report["groups"][tag]["trace"][k]["rounding"] for tag in ("ordinary", "script")),
              "controls")
    print(ev.count)


if __name__ == "__main__":
    verify()
