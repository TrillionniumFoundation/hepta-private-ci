"""Read-only audit without models, recordings, scientific solvers or local paths."""
import math
from verify_extension import read, check, sha, close
from verify_bilateral import sign
import verify_extension as ev

STAGES = {"cal": (512, 8), "outer": (883, 27), "rav0": (1440, 24), "rav1": (1440, 24)}
BODIES = ("leak", "centered")


def sources(d):
    for k, h in d["sources"].items():
        check(sha(k) == h, k)


def table(row):
    x = row["x"]
    mode = row["mode"]
    widths = {"shared": [1]*4, "initial": [2]*4, "adaptive": [2, 4, 8, 16]}[mode]
    check(len(x) == sum(widths) and all(len(v) == 6 and min(v) >= 0 and max(v) <= 1 for v in x), "nodes")
    continued = {}
    for leaf in range(16):
        rows = [x[sum(widths[:t])+leaf*w//16] for t, w in enumerate(widths)]
        theta = rows[0][4]
        check(rows[0][5] == 1 and 0 <= theta <= 1, "initial exposure")
        for t, v in enumerate(rows):
            check(v[5] in (0, 1) and max(v[:4]) <= v[5], "active only")
            close(v[4], v[5]*theta, "virtual share")
            if t:
                parent = (t, leaf*widths[t-1]//16)
                check(v[5] <= rows[t-1][5] and continued.setdefault(parent, v[5]) == v[5], "stopping time")
        quantity = [sum(r[i] for r in rows) for i in range(4)]
        check(max(quantity)+theta <= 1.+1.e-10 and
              sum(x*y for x, y in zip(quantity, (4, 8, 8, 16))) <= 15.*(1.-theta)+1.e-10, "hard caps")
    check(-1.e-10 <= row["upper"]-row["lower"] <= 1.e-8 and row["max_residual"] < 1.e-9, "solution")
    if "trace" in row:
        trace = row["trace"]
        check(sum(v[3] for v in trace) == row["calls"] and row["max_dual_error"] < 1.e-8, "master")
        close(trace[-1][0], row["lower"], "lower")
        close(trace[-1][1], row["upper"], "upper")
        for prev, now in zip(trace, trace[1:]):
            check(prev[0] <= now[0]+1.e-11 <= now[1]+2.e-10 and now[1] <= prev[1]+1.e-11, "progress")
    else:
        check(row["rules"] == 676 and row["policy"] in range(676), "selection")


def receipt(r, n):
    count = r["deliveries"] if "deliveries" in r else r["served"]
    check(sum(count) == 4*n and r["steps"] == sum(v*(j+1) for j, v in enumerate(count))
          and r["calls"] == 4*r["steps"] and r["windows"] == sum(v*w for v, w in zip(count, (4, 5, 6, 8)))
          and r["error"] < 1.e-10 and r.get("changed", 0) == 0 and r["continuous_error"] <= 12./2**24+1.e-12,
          "receipts")


def holm(pairs, n):
    check(len(pairs) == n, "tests")
    adjusted = 0.
    for j, row in enumerate(sorted(pairs, key=lambda z: z["p"])):
        close(sign(row["wins"], row["losses"]), row["p"], "exact sign")
        adjusted = max(adjusted, min(1., (n-j)*row["p"]))
        close(adjusted, row["holm"], "Holm")


def verify():
    book, result, impact = [read("rebalance-"+k) for k in ("freeze", "results", "explain")]
    for doc in (book, result, impact):
        sources(doc)
    for name, groups in book["models"].items():
        for k, row in groups.items():
            table(row)
            p = row["mean"]
            for a, c in zip(row["ce"], (row["upper"], row["lower"])):
                close((1.-p)*math.exp(-.4*a)/.4+p*math.exp(-2.*a)/2., c, "certainty")
            check(row["n"] == 512 and row["cells"] == 11869, "same calibration")
        z = impact["shifts"][name]
        close(z["outer"]-z["calibration"], z["mass"]+z["within"], "composition")
    pairs = []
    total, paid = 0, 0
    for s, (n, actors) in STAGES.items():
        report, live = result["corpora"][s], read(f"rebalance-{s}-live")
        sources(live)
        check(live["n"] == report["n"] == n and live["actors"] == report["actors"] == actors
              and live["elf"] == read("debit-build")["shared"], "person count")
        rows = [item for g in live["models"].values() for item in g["plans"].values()]
        for v in rows:
            receipt(v, n)
        check(len(rows) == 30 and live["served"] == 120*n and
              live["payments"] == sum(v["calls"] for v in rows), "payments")
        total += live["served"]
        paid += live["payments"]
        for body in BODIES:
            z = impact["panels"][s][body]
            r = report["models"]
            for label, k in (("base", "neural"), ("dynamic", "adaptive")):
                a = z[label]
                close(a["ce"], r[body+"_"+k]["known"], "same prices", 1.e-8)
                check(1.-1.e-9 <= a["effective"] <= n+1.e-9 and
                      0. <= a["max_weight"] <= a["top5"] <= 1.+1.e-9, "concentration")
                close(sum(a["worst"]), 1., "worst", 1.e-8)
            close(z["delta"], z["allocation"]+z["duration"], "switch attribution")
            close(z["delta"], sum(z["attribution"].values()), "head attribution", 1.e-8)
        for name, row in report["differences"].items():
            left, right = (report["models"][k] for k in name.split("__"))
            close(left["ce"][0]-right["ce"][1], row["ce"][0], "lower difference")
            close(left["ce"][1]-right["ce"][0], row["ce"][1], "upper difference")
            check(row["wins"]+row["losses"] <= actors, "actors")
            if not s.startswith("rav"):
                a, b, c = row["loss_improvement"]
                check(a <= b+1.e-10 and b <= c+1.e-10 and row["transport"] < 1.e-9, "shared adversary")
                if s == "outer":
                    check(c < 0., "reversal")
            if s != "cal":
                pairs.append(row)
    holm(pairs, 27)
    check(total == 513000 and paid == 4140792, "total")
    print(ev.count)


if __name__ == "__main__":
    verify()
