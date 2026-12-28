"""Verify four-date training bounds, stopping comparisons and live versus batch evidence."""
import math
import numpy as np
import verify_extension as ev
from verify_extension import read, sha, check, close
from dates_opt import choices, RISKS, SIG
from dates_threshold import scan, transform


def verify():
    lock = read("dates-data")
    z = read("dates-freeze")
    out = read("dates-results")
    native, live = read("dates-native"), read("dates-live")
    check(lock["source"] == sha("novel-freeze.json") and lock["panel"] == sha("av-training.json")
          and z["inputs"] == sha("dates-data.json") and out["freeze"] == sha("dates-freeze.json")
          and out["code"] == sha("dates_eval.py") and out["inputs"] == sha("novel-panel.json"), "identity")
    for f, h in z["source"].items():
        check(sha(f) == h, "training source")
    for tag, s in lock["sets"].items():
        check(s["endpoint_error"] < 1.e-10 and all(v == [63]*16 for v in s["bins"].values()),
              "old predictions")
    table = z["policies"]
    check(len(table) == 104 and set(table) == set(dict(choices())), "grid")
    close(z["worst_gap"], max(v["gap"] for v in table.values()), "maximum")
    for name, (subset, criterion, kind, mode) in choices():
        r = table[name]
        close(r["scores"][criterion], r["value"], "criterion")
        close(r["linear"]+r["correction"], r["gap"], "support")
        check(0 <= r["gap"] < 1.11e-7 and len(r["table"]) == 64 and
              0 <= r["correction"] <= math.log(4.)*r["tau"]/2+1.e-11, "bound")
        check(r["use"] == sorted(r["use"]) and max(r["use"]) <= 15.+1.e-10 and
              r["tree"] == sorted(r["tree"]), "budget")
        if mode == "feedback":
            for nested in ("preset", "wait"):
                ref = table[name[:-8]+nested]
                check(r["value"]+r["gap"] >= ref["value"]-1.e-10, "information")
        if mode == "wait":
            check(r["use"][:3] == [0.]*3, "no initial output")
    n = 0
    for k, p in out["panels"].items():
        expected = {key.split("_", 1)[1] for key in table if key.startswith(p["calibration"]+"_")}
        base = p["policies"][p["primary"]]
        check(len(expected) == 52 and expected == set(p["policies"]) and
              expected-{p["primary"]} == set(p["comparisons"]), "panel")
        for v in p["counts"].values():
            check(sum(v) == p["n"] and len(v) == 16, "coverage")
        check(p["check"]["chunk_error"] <= 1.e-12 and p["check"]["mass_error"] < 1.e-12,
              "live carry")
        n += p["n"]
        for key, r in p["policies"].items():
            check(r["direct"] <= 1.e-10 and r["rounding"] < 2.24e-7 and
                  r["peak"] <= 16.+1.e-10 and r["resources"] == sorted(r["resources"]), "quality")
            u = r["values"]
            close(u["final"], r["stages"][-1], "terminal")
            close(-4.*math.log(transform(r["stages"]).mean()), u["fixed"], "uniform")
            check(u["neutral"]+1.e-11 >= max(u["fixed"], u["forward"]), "risk")
            if key != p["primary"]:
                c = p["comparisons"][key]
                for label, field in (("delta", "fixed"), ("final", "final")):
                    close(c[label], base["values"][field]-u[field], "contrast")
                check(c["win"]+c["loss"] <= p["actors"] and c["delete"][0] <= c["delete"][1],
                      "deletions")
        for kind in SIG:
            ref = p["policies"][f"forward_{kind}_feedback"]
            values = live["summary"][k+"_"+kind]["stages"]
            for a, b in zip(ref["stages"], values, strict=True):
                close(a, b, "stream score", ref["rounding"]+1.e-11)
    check(n == 1459 and n*52 == out["plans"] == native["plans"] and
          native["stops"] == [n*52]*4 and native["reads"] == n*520 and
          native["calls"] == n*2080 and native["refused"] == n*104 and
          native["trace"] == out["trace"] and native["mismatch"] == 0, "HIA trace")
    check(live["elf"] == native["shared"] == read("debit-build")["shared"] and
          live["record"] == sha("dates-results.json") and live["engine"] == sha("dates_live.py")
          and live["check"] == sha("dates_check_live.py") and live["outputs"] == 171*n*16 and
          live["paths"] == n*16 and live["calls"] == (live["paths"]+live["extra"])*10
          and live["max_error"] < 1.e-10, "prefix-only execution")
    thresholds = read("dates-threshold")
    recomputed = scan()
    check(thresholds["data"] == recomputed["data"], "horizons")
    for k, r in thresholds["panels"].items():
        x = recomputed["panels"][k]
        for key in ("even", "possible", "certain"):
            close(x["wait"][key], r["wait"][key], "critical hazard")
        for key, a in x["against"].items():
            b = r["against"][key]
            check(a["preferred"] == b["preferred"], "preference")
            if "crossing" in a:
                close(a["crossing"], b["crossing"], "clock")


if __name__ == "__main__":
    verify()
    print(ev.count)
