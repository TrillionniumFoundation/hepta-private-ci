"""Verify scoring coordinates, gaps, all policy transfers and external summaries without private traces."""
from math import expm1, log
from verify_extension import read, check, close, sha
import verify_extension as ev


def node(r, s):
    def invert(m):
        return .5+(log(4*s-1.)-log(expm1(s*m)))/s
    check(1 <= r["steps"] <= 128 and 0 < r["lower"] <= r["upper"]+1.e-10 and
          r["independent"] <= r["upper"]+1.e-10, "interval")
    close(max(0., r["upper"]-r["lower"]), r["gap"], "width")
    check(max(r[k] for k in ("gap", "max_residual", "max_restricted", "max_transport")) < 1.e-8, "solve")
    for v, m in zip([*r["ce"], r["known"]], ["upper", "lower", "independent"]):
        close(invert(r[m]), v, "root score")
    close(sum(x[1] for x in r["support"]), 1., "probabilities")
    check(all(k in range(676) and 0. < w <= 1. for k, w in r["support"]), "rules")


def verify():
    doc, result, base, old = map(read, ("level-freeze", "level-results", "bilateral-stop", "bilateral-results"))
    for d in (doc, result, base, old):
        for k, v in d["sources"].items():
            path = "historical_bilateral/" + k if d is result and k == "level_eval.py" else k
            check(sha(path) == v, path)
    check(len(doc["models"]) == 20 and result["models"].keys() == doc["models"].keys() ==
          base["models"].keys() and doc["rows"] == 512 and result["rows"] == 883 and
          result["cells"] == 19445, "scope")
    for s, changed in [(1.5, 1), (3., 4)]:
        moves, wins, losses, keep = 0, 0, 0, 0
        for name, r in doc["models"].items():
            a, b = (r[f"{s}_{shift}"] for shift in (0., .5))
            for m in (a, b):
                node(m["tree"], s)
                node(m["constant"], s)
                check(m["tree"]["lower"] <= m["constant"]["upper"]+1.e-10 and all(
                      k in (0, 27, 189, 675) for k, _ in m["constant"]["support"]), "calibration")
            transfer = base["models"][name]["tree"]["support"]
            table = result["models"][name][str(s)]
            values = table["values"]
            for k, p in dict(tree=a["tree"]["support"], constant=a["constant"]["support"], keep=[[675, 1.]],
                             exponential=transfer, shifted=b["tree"]["support"]).items():
                v = values[k]
                node(v, s)
                check(v["support"] == p, "applied policy")
                z = v["scores"]
                close(sum(z["delivered"]), 1., "deliveries")
                close(sum(i*x for i, x in enumerate(z["delivered"])), z["extra_reads"], "effort")
                close(z["cost"], (z["production"]+z["observation"])/256., "charges")
                if k != "tree":
                    lo, hi = table["differences"][k]
                    close(values["tree"]["ce"][0]-v["ce"][1], lo, "lower")
                    close(values["tree"]["ce"][1]-v["ce"][0], hi, "upper")
                    check(lo <= hi+1.e-10, "contrast")
            for k in ("exact", "saved", "characters", "production", "motion", "frame", "energy", "cost"):
                close(values["exponential"]["scores"][k], old["models"][name]["tree"][k], k)
            check(values["tree"] == values["exponential"], "identical rule")
            moves += values["tree"]["support"] != values["shifted"]["support"]
            delta = table["differences"]
            wins += delta["constant"][0] > 1.e-10
            losses += delta["constant"][1] < -1.e-10
            keep += delta["keep"][0] > 1.e-10
            check(delta["shifted"][0] > -1.e-10, "shift direction")
        check((moves, wins, losses, keep) == (changed, 10, 7, 20), "counts")
    print(ev.count)


if __name__ == "__main__":
    verify()
