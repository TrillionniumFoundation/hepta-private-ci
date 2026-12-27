"""Audit empirical ratio bounds, nested menus, dual diagnostics and charged mixtures."""
import math
from verify_extension import check, close, read, sha
import verify_extension as ev


def verify():
    fit = read("joint-votes-freeze")
    result = read("joint-votes-results")
    actual = read("joint-votes-live")
    for doc in (fit, result, actual):
        for k, v in doc["sources"].items():
            check(sha(k) == v, k)
    check(len(fit["models"]) == 12 and len(fit["order"]) == 8
          and sum(fit["initial"]) == fit["cases"] == 512, "protocol")
    for key, row in fit["models"].items():
        kind, law, width = key.split("_")
        check(len(row["prices"]) == 1+(kind == "split") and len(row["x"]) == 1+(kind != "single"),
              "conditioning")
        for x in row["x"]:
            check(min(x) >= 0. and len(x) == int(width), "domain")
            close(sum(x), 1., "mass")
        for sub in row["prices"]:
            close(max(0., sub["upper"]-sub["lower"]), sub["ratio_gap"], "interval")
            close(-4.*math.log(sub["upper"]), sub["gain"][0], "gain lower")
            close(-4.*math.log(sub["lower"]), sub["gain"][1], "gain upper")
            check(sub["ratio_gap"] < 1.e-9 and sub["residual"] < 1.e-10 and
                  sub["steps"] == len(sub["history"]) and sub["upper"] <= 1.+1.e-10, "fit")
            for a, b in zip(sub["history"], sub["history"][1:]):
                check(a[0] <= b[0] <= b[1]+1.e-10 and b[1] <= a[1], "monotonic bounds")
        if kind == "joint":
            for name in ("single", "split"):
                check(row["prices"][0]["lower"] <= fit["models"][key.replace(kind, name)]["pooled"][
                    "upper"]+1.e-10, "action containment")
        if width == "8" and kind != "split":
            check(row["prices"][0]["lower"] <= fit["models"][key[:-1]+"4"]["pooled"]["upper"]+1.e-10,
                  "extra offers")
        metric = "lower" if law == "robust" else "independent"
        close(result["panels"]["cal"]["models"][key][metric], -4.*math.log(row["pooled"]["upper"]),
              "direct training price", tol=1.e-9)
    for stage, n in (("cal", 512), ("outer", 883)):
        base = result["panels"][stage]
        live = actual["panels"][stage]
        for section in (base, live):
            check(section["models"].keys() == fit["models"].keys(), "sets")
            for key, row in section["models"].items():
                close(row["ce"]-section["reference"], row["independent"], "independent")
                for cont in [row]+[v for k, v in row.items() if k.startswith("vs_")]:
                    close(cont["lower"], -4.*math.log(cont["ab"]["upper"]), "lower")
                    close(cont["upper"], 4.*math.log(cont["ba"]["upper"]), "upper")
                    check(cont["lower"] <= cont["independent"]+1.e-10 <= cont["upper"]+2.e-10,
                          "independence admissible")
                    for direction in ("ab", "ba"):
                        r = cont[direction]
                        check(r["gap"] <= 1.e-10 and r["floor"] > 0., "ratio")
                        for z in r["history"]:
                            close(z["numerator"]-z["trial"]*z["denominator"], z["value"], "trial")
                            check(z["error"] < 1.e-10 and z["upper"] >= z["value"]-1.e-10, "support")
        check(len(live["execution"]) == 13, "reference and deployments")
        for key, meta in live["execution"].items():
            for row in meta["capital"]:
                check(sum(row) == 2**24 and min(row) >= 0 and all(type(x) == int for x in row), "Q24")
            width = len(meta["capital"][0])
            check(meta["content"] <= (width+4.)/2**24+1.e-10 and meta["charge"] <= width+1.+1.e-10
                  and meta["changed"] <= n*12, "ceiling")
            if key != "L":
                close(meta["max_ce"], max(abs(base["models"][key][tag]-live["models"][key][tag])
                      for tag in ("lower", "upper", "independent")), "reconciliation")
    check(actual["rows"] == (512+883)*3*13 and actual["calls"] == actual["rows"]*40
          and actual["stops"] == actual["rows"]*4 and actual["elf"] == read("debit-build")["shared"],
          "HIA")
    print(ev.count)


if __name__ == "__main__":
    verify()
