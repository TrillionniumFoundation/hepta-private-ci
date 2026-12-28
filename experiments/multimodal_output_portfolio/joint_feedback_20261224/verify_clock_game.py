"""Reconcile participant exclusions, the nominal-clock limit and the charged-clock comparisons."""
import math
from verify_nested import price
from verify_extension import read, sha, check, close
import verify_extension as ev


def verify():
    fit, out, ref = (read(k) for k in ("clock-fit-freeze", "clock-fit-results", "nested-freeze"))
    for doc in (fit, out):
        for name, expected in doc["sources"].items():
            check(sha(name) == expected, name)
    check(fit["fits"] == 6*(2*2*2+8*2*2) and fit["rows"] == 512 and out["rows"] == 883,
          "complete panel")
    counts = {"now": [0, 0], "late": [0, 0]}
    for name, rules in fit["models"].items():
        check(set(rules) == {"now", "late", "now_stress", "late_stress"}, "clocks")
        for row in rules.values():
            price(row["tree"])
            price(row["constant"])
            check(row["tree"]["lower"] <= row["constant"]["upper"]+1.e-10, "admissible choice")
        for key in ("constant", "tree"):
            old = ref["models"]["0"][name]["adaptive"][key]
            close(old["upper"], rules["now"][key]["upper"], "homogeneous representation")
            check(old["support"] == rules["now"][key]["support"], "replicate choices")
        for tag, other in (("late", "now"), ("now", "late")):
            a = fit["exclusions"][name][tag]
            check(0 <= a["wins"]+a["losses"] <= 8 and a["minimum"] <= a["mean"] <= a["maximum"]
                  and a["minimum"] <= a["median"] <= a["maximum"] and a["max_gap"] < 1.e-8, "folds")
            for j in range(2):
                counts[tag][j] += a["changed"][j]
                check(0 <= a["changed"][j] <= 8 and 1 <= a["policies"][j] <= 8 and
                      0 <= a["variation"][j] <= a["changed"][j]/8.+1.e-10, "policy changes")
            s = out["models"][name][tag]
            v = s["values"]
            for label, original in (("constant", rules[tag]["constant"]), ("tree", rules[tag]["tree"]),
                    ("stress", rules[tag+"_stress"]["tree"]), ("transfer", rules[other]["tree"]),
                    ("stress_constant", rules[tag+"_stress"]["constant"])):
                check(v[label]["support"] == original["support"] and v[label]["gap"] < 1.e-8 and
                      v[label]["ce"][0] <= v[label]["known"]+1.e-10, "frozen evaluation")
                close(math.exp(-v[label]["ce"][0]/4.)-math.exp(-v[label]["ce"][1]/4.),
                      v[label]["gap"], "moment width")
            for k, delta in s["differences"].items():
                first, second = k.split("__")
                close(v[first]["ce"][0]-v[second]["ce"][1], delta[0], "first")
                close(v[first]["ce"][1]-v[second]["ce"][0], delta[1], "second")
            other_v = out["models"][name][other]["values"]
            close(v["keep"]["ce"][0], other_v["keep"]["ce"][0], "common delivery")
            for metric in ("exact", "characters", "production", "saved"):
                close(v["transfer"]["scores"][metric], other_v["tree"]["scores"][metric],
                      "same action, different utility")
    check(counts == {"now": [16, 4], "late": [25, 0]}, "sensitivity")
    print(ev.count)


if __name__ == "__main__":
    verify()
