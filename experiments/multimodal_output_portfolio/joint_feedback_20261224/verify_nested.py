"""Inspect posterior support, both saddle bounds and same-law comparisons in the reported panel."""
import math
from verify_extension import check, close, read, sha
import verify_extension as ev


def price(r):
    close(max(0., r["upper"]-r["lower"]), r["gap"], "precision")
    check(0. < r["lower"] <= r["upper"]+1.e-10 and r["gap"] < 1.e-8 and
          r["independent"] <= r["upper"]+1.e-10 and len(r["trace"]) == r["steps"], "bounds")
    close(r["ce"][0], -4*math.log(r["upper"]), "min CE")
    close(r["ce"][1], -4*math.log(r["lower"]), "max CE")
    close(sum(p for _, p in r["support"]), 1., "mixture")
    check(all(0 <= i < 676 and p >= 0. for i, p in r["support"]), "nonanticipation")
    low, high = 0., math.inf
    for a, b, current, cap, matrix_gap, transport_gap, residual in r["trace"]:
        check(low <= a <= b+1.e-10 and b <= high and current <= a+1.e-10 and b <= cap+1.e-10
              and abs(matrix_gap) < 1.e-8 and abs(transport_gap) < 1.e-9 and residual < 1.e-10,
              "finite game and pricing")
        low, high = a, b
    close(low, r["lower"], "final minimum")
    close(high, r["upper"], "final maximum")


def verify():
    fit, out, pair = [read("nested-"+x) for x in ("freeze", "results", "pairs")]
    for doc in (fit, out, pair):
        for k, v in doc["sources"].items():
            check(sha(k) == v, k)
    check(fit["rows"] == 512 and out["rows"] == pair["rows"] == 883 and
          set(fit["models"]) == set(out["models"]) == set(pair["models"]) == {"0", "1"}, "panels")
    wins = better = 0
    for fee, t in fit["models"].items():
        check(len(t) == 6, "models")
        for name, laws in t.items():
            for key, v in laws.items():
                check(v["tree"]["lower"] <= v["constant"]["upper"]+1.e-10 and
                      all(k in (0, 27, 189, 675) for k, _ in v["constant"]["support"]), "constant")
                for row in v.values():
                    price(row)
                    check(row["lower"] <= row["evaluated"][1]+1.e-10 and
                          row["evaluated"][0] <= row["upper"]+1.e-10, "direct evaluation")
                r = out["models"][fee][name][key]
                vals = r["values"]
                best = vals["optimal"]
                opposite = laws["fixed" if key == "adaptive" else "adaptive"]
                check(vals["constant"]["support"] == v["constant"]["support"] and
                      best["support"] == v["tree"]["support"] and vals["continue_all"]["support"] ==
                      [[675, 1.]] and vals["transferred"]["support"] == opposite["tree"]["support"]
                      and vals["independent"]["support"] == [[v["tree"]["choice"], 1.]], "frozen")
                for tag, row in vals.items():
                    price(row)
                    if key == "fixed":
                        close(row["scores"]["ce"], -4*math.log(row["independent"]), "tower property")
                    if tag == "optimal":
                        continue
                    a = pair["models"][fee][name][key][tag]
                    d = r["differences"][tag]
                    close(d[0], best["ce"][0]-row["ce"][1], "worst CE delta", tol=1.e-8)
                    close(d[1], best["ce"][1]-row["ce"][0], "worst CE delta", tol=1.e-8)
                    close(a["independent"], 4*math.log(row["independent"]/best["independent"]), "known law")
                    check(a["lower"]-1.e-9 <= d[0] <= d[1]+1.e-10 <= a["upper"]+2.e-9,
                          "common law enclosure")
                    if a["exact_tie"]:
                        check(a["lower"] == a["upper"] == 0. and best["support"] == row["support"], "tie")
                    else:
                        close(a["lower"], -4*math.log(a["ab"]["upper"]), "min")
                        close(a["upper"], 4*math.log(a["ba"]["upper"]), "max")
                        for side in ("ab", "ba"):
                            p = a[side]
                            close(max(0., p["upper"]-p["value"]), p["gap"], "ratio uncertainty")
                            for lo, hi, test, gap, residual in p["trace"]:
                                check(lo <= hi+1.e-10 and test <= lo+1.e-10 and residual < 1.e-10
                                      and gap < 1.e-9, "joint price")
                    if key == "adaptive" and fee == "0":
                        wins += int(tag == "transferred" and a["lower"] > 0.)
                        better += int(tag == "constant" and a["lower"] > 0.)
    check((wins, better) == (6, 1), "paired interpretation")
    print(ev.count)


if __name__ == "__main__":
    verify()
