"""Reconcile all seeds, training histories, input bindings, Q24 calls and corrected paired tests."""
from collections import Counter
import math
from verify_extension import check, close, read, sha
from verify_nested import price
import verify_extension as ev


def sign(w, l):
    n = w+l
    return min(1., 2.*sum(math.comb(n, j) for j in range(min(w, l)+1))/2**n)


def verify():
    fit, cal, outer, stop, report, live = [read("bilateral-"+k) for k in
        ("freeze", "cal-live", "outer-live", "stop", "results", "execute")]
    for doc in (fit, cal, outer, stop, report, live):
        for k, v in doc["sources"].items():
            check(sha(k) == v, k)
    initial = {s: set() for s in ("6101", "6102", "6103")}
    models = fit["models"]
    check(len(models) == len(cal["models"]) == len(outer["models"]) == 60 and
          len(stop["models"]) == 20 and stop["models"].keys() == report["models"].keys() ==
          live["models"].keys(), "suite")
    check(cal["rows"] == stop["rows"] == 512 and outer["rows"] == report["rows"] == 883
          and cal["elf"] == outer["elf"] == live["elf"] == read("debit-build")["shared"], "execution")
    for k, row in models.items():
        name, seed = k.rsplit("_", 1)
        initial[seed].add(row["initial"])
        group = stop["models"][name]
        check(row["parameters"] == 8450 and row["error"] < 1.e-10 and
              len(row["trace"]) == 48 and row["seconds"] > 0 and row["cpu_seconds"] > 0, "updates")
        check(all(v > 0 for v in row["metrics"]["48"]["changed"].values()) and
              group["train"][int(seed)-6101] == row["metrics"]["48"]["choice"], "connected")
        for step, r in row["metrics"].items():
            close(sum(r["by_time"]), 1., "translation")
            check(min(r["by_time"]) >= 0. and r["best"] >= r["full"]-1.e-10 and
                  r["best"] >= r["ce"]-1.e-10 and r["ce"] >= r["full"]-1.e-10, "envelope")
            p = .5 if name.endswith("joint") else 0.
            close(math.exp(-r["ce"]/4.), p*math.exp(-r["best"]/4.)+(1.-p)*math.exp(-r["full"]/4.),
                  "root exposure")
            if step != "48":
                close(r["ce"], row["trace"][int(step)][0], "step")
        for obs in (cal, outer):
            z = obs["models"][k]
            check(z["calls"] == 40*obs["rows"] and z["minimum_cash"] >= 0
                  and z["content_error"] < 3.e-7 and z["changed"] == 0 and z["units"] <= 9,
                  "at each date")
    check(all(len(v) == 1 for v in initial.values()) and len(set.union(*initial.values())) == 3, "matched")
    for name, r in stop["models"].items():
        for key in ("tree", "constant"):
            price(r[key])
        check(r["tree"]["lower"] <= r["constant"]["upper"]+1.e-10 and
              r["tree"]["lower"] <= r["checked"][1]+1.e-10 and r["tree"]["upper"] >= r["checked"][0]-1.e-10,
              "calibration")
        a = live["models"][name]
        check(a["rows"] == sum(a["deliveries"]) and a["steps"] == sum(
              (j+1)*v for j, v in enumerate(a["deliveries"])) and a["read"] ==
              sum(n*k for n, k in zip((4, 5, 6, 8), a["deliveries"])) and a["calls"] == 4*a["steps"]
              and a["content"] < 1.e-10 and a["changed"] == 0, "live receipts")
        for tag, v in report["models"][name].items():
            close(v["saved"], a["methods"][tag]["saved"], "reads")
            close(sum(v["delivered"]), 1., "arrival")
            close(1.5-sum(j*p for j, p in enumerate(v["delivered"])), v["saved"], "duration")
            close(v["cost"], (v["production"]+v["observation"])/256., "recorded charge")
            check(v["gap"] < 1.e-8 and v["ce"][0] <= v["known"]+1.e-10 and
                  0 <= v["exact"] <= v["characters"]+1.e-10 <= 1.+2.e-10, "metric")
    check(live["calls"] == sum(v["calls"] for v in live["models"].values()) == 5223072
          and live["rows"] == sum(v["rows"] for v in live["models"].values()) == 593376, "total")
    pairs = report["paired"]
    check(len(pairs) == 48 and Counter(v["kind"] for v in pairs.values()) ==
          {"stop": 10, "risk": 10, "body": 16, "signed": 12}, "all comparisons")
    largest = 0.
    for j, (name, r) in enumerate(sorted(pairs.items(), key=lambda v: v[1]["p"])):
        a, b = [report["models"][k]["tree"] for k in name.split("__")]
        close(a["ce"][0]-b["ce"][1], r["adverse"][0], "adverse lower")
        close(a["ce"][1]-b["ce"][0], r["adverse"][1], "adverse upper")
        check(r["wins"]+r["losses"] <= 27 and r["minimum"] <= r["actor_mean"] <= r["maximum"], "actor")
        close(sign(r["wins"], r["losses"]), r["p"], "sign")
        largest = max(largest, min(1., (48-j)*r["p"]))
        close(largest, r["holm"], "Holm")
        for k in ("known", "exact", "saved", "characters", "brier", "production"):
            close(a[k]-b[k], r[k], k)
    print(ev.count)


if __name__ == "__main__":
    verify()
