"""Verify the reported Bellman, fractional program, execution and policy-swap relationships."""
import math
from verify_extension import check, close, read, sha
import verify_extension as ev


def comparison(v, a=None, b=None):
    check(v["lower"] <= v["independent"]+1.e-10 <= v["upper"]+2.e-10
          and v["gap"] < 1.e-9 and v["error"] < 1.e-10, "paired range")
    if a is not None:
        close(a["ce"]-b["ce"], v["independent"], "fixed law")


def verify():
    fit, result, observed, swap = [read("exit-"+k) for k in ("freeze", "results", "live", "swap")]
    for doc in (fit, result, observed, swap):
        for k, v in doc["sources"].items():
            check(sha(k) == v, k)
    check(fit["rows"] == sum(fit["nodes"]) == 512 and result["rows"] == sum(result["nodes"]) == 883
          and fit["policies"] == (1+(1+2**2)**2)**2 == 676, "population")
    total = size = mixed = 0
    for key, table in observed["models"].items():
        seeds = 1 if key.startswith("lookup") else 3
        for code, r in table.items():
            check(0 <= int(code) < 676 and r["rows"] == sum(r["delivery"]) == 4*seeds*883 and
                  r["batches"] == 40*seeds and r["changed"] == 0 and r["content"] < 1.e-10,
                  "actual responses")
            check(r["steps"] == sum((j+1)*v for j, v in enumerate(r["delivery"])) and
                  r["reads"] == sum(k*v for k, v in zip((4, 5, 6, 8), r["delivery"])), "read count")
            close(r["seconds"], sum(r["seconds_by_deadline"]), "timing")
            total += 4*r["steps"]
            size += r["rows"]
    check(size == 201324 and total == observed["calls"] == 1724560
          and observed["elf"] == read("debit-build")["shared"], "settlement")
    check(fit["models"].keys() == result["models"].keys() == swap["models"].keys()
          and set(fit["models"]) == {"0", "1", "4"}, "fees")
    for fee, rows in fit["models"].items():
        check(len(rows) == 6 and len(swap["models"][fee]) == 5, "groups")
        for name, v in rows.items():
            for spec, r in v.items():
                close(-4.*math.log(r["upper"]), r["gain"][0], "gain lower")
                close(-4.*math.log(r["lower"]), r["gain"][1], "gain upper")
                close(max(0., r["upper"]-r["lower"]), r["gap"], "bounds")
                check(r["gap"] < 1.e-9 and r["upper"] <= 1.+1.e-10, "accuracy")
                if "evaluated" in r:
                    check(r["evaluated"][0] <= r["upper"]+1.e-10 and
                          r["lower"] <= r["evaluated"][1]+1.e-10 and
                          r["evaluated"][1]-r["lower"] < 2.e-9, "recheck")
                    pairs = [(q[0], q[1]) if spec == "mixed" else (q[-2], q[-1])
                             for q in r["history"]]
                    for (a, b), (c, d) in zip(pairs, pairs[1:]):
                        check(a <= c <= d+1.e-10 and d <= b, "nested")
                    close(pairs[-1][0], r["lower"], "last lower")
                    close(pairs[-1][1], r["upper"], "last upper")
                if spec.startswith("fixed"):
                    check(r["policy"] in (0, 27, 189, 675), "constant")
            x = v["mixed"]["support"]
            mixed += int(len(x) > 1)
            close(sum(p for k, p in x), 1., "mixture")
            check(min(p for k, p in x) >= 0 and v["mixed"]["upper"] <= v["robust"]["upper"]+1.e-10
                  and v["robust"]["upper"] <= v["fixed_robust"]["upper"]+1.e-10, "menus")
            a = result["models"][fee][name]
            b = a["measures"]
            for spec, z in b.items():
                comparison(z["vs_continue"], z, b["continue"])
                close(sum(z["allowed"]), 1., "probability")
                for j, val in enumerate(z["delivered"]):
                    close(val, (sum(z["allowed"][j:])+(3-j)*z["allowed"][j])/4., "delivery")
                close(z["saved"], 1.5-sum(j*p for j, p in enumerate(z["delivered"])), "saved")
                close(z["posted"], int(fee)*z["extra_reads"]/256., "external charge")
                close(z["cost"], (z["observation"]+z["production"])/256., "internal charge")
                menu = x if spec == "mixed" else [(675 if spec == "continue" else v[spec]["policy"], 1.)]
                close(z["saved"], sum(p*observed["models"][name][str(k)]["saved"] for k, p in menu),
                      "actual savings")
            for pair, delta in a["pairs"].items():
                l, r = pair.split("__")
                alt = b[r] if r in b else result["models"][fee]["leak_fixed"]["measures"]["robust"]
                comparison(delta, b[l], alt)
            if name == "leak_fixed":
                continue
            s = swap["models"][fee][name]
            u, t = s["corners"], s["terms"]
            for label, l, r in (("decision_L", "01", "00"), ("decision_alt", "11", "10"),
                                ("body_L", "10", "00"), ("body_alt", "11", "01"), ("total", "11", "00")):
                comparison(t[label], u[l], u[r])
            for stat in ("lower", "upper", "independent"):
                close(t["total"][stat], a["pairs"]["robust__leak_fixed_robust"][stat], "paired sum")
            for one, two in (("decision_L", "body_alt"), ("decision_alt", "body_L")):
                check(t[one]["lower"]+t[two]["lower"] <= t["total"]["lower"]+1.e-10 and
                      t[one]["upper"]+t[two]["upper"] >= t["total"]["upper"]-1.e-10, "joint effects")
    check(mixed == 1, "randomization")
    print(ev.count)


if __name__ == "__main__":
    verify()
