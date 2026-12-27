"""Validate frozen sources, bounds, nested comparisons, costs and all stated contrasts."""
import math
import numpy as np
from av_opt import ETA
from bank_opt import tasks
from bank_policy import BASE, CONTRASTS
from resource_opt import C
from verify_extension import read, check, close, sha
import verify_extension as ev


def verify():
    fit = read("bank-freeze")
    results = read("bank-results")
    live = read("bank-live")
    for section in (fit, results, live, read("bank-cal-data"), read("bank-outer-data")):
        for path, h in section["sources"].items():
            check(sha(path) == h, "binding")
    bins = {}
    for stage, n, people in (("cal", 512, 8), ("outer", 883, 27)):
        samples, data = read("bank-"+stage), read("bank-"+stage+"-data")
        check(samples["rows"] == n == samples["inputs"] and samples["people"] == people
              and samples["cutoffs"] == 2*n and samples["previous"] == 2469
              and samples["known"]+samples["short"]+samples["broken"] == 0, "samples")
        check(samples["code"] == sha("bank_source.py") and samples["extraction"] == sha("av_extract.py")
              and samples["protocol"] == sha("PORTFOLIO_BANK.md")
              and data["panel"] == sha("bank-"+stage+".json"), "panel binding")
        for subset, r in data["sets"].items():
            count = np.asarray(r["per_node"])
            check(len(count) == 16 and count.sum() == r["rows"]
                  and r["rows"] == (samples["new"] if subset == "script" else n-samples["new"])
                  and r["actors"] == people, "partition")
            bins[stage, subset] = count
    styles = dict(tasks())
    check(set(fit["models"]) == set(styles) and len(styles) == 48, "complete")
    n = 0
    for key, (subset, risk, mode, family) in styles.items():
        row = fit["models"][key]
        close(row["value"], row["ce" if risk == "fixed" else "forward"], "root")
        close(row["correction"]+row["linear"], row["gap"], "gap")
        close(row["gap"], min(v["gap"] for v in row["rounds"]), "iterate")
        check(row["max_error"] < 1.e-10 and abs(row["lp_error"]) < 1.e-8 and
              row["correction"] <= .5*row["tau"]*math.log(4)+1.e-11 and
              0. <= row["gap"] < 1.e-6 and len(row["table"]) == 64, "support")
        check(row["compact"] == (3 if subset == "script" else 4)*(4 if mode == "single" else 30)
              and row["dimension"] == len(family)*row["compact"], "price reduction")
        close(np.array(row["amounts"]).sum(1) @ C, row["used"][-1], "calibration budget")
        for other, (s, r, m, g) in styles.items():
            if (s, r) == (subset, risk) and set(g) <= set(family) and (m == mode or mode == "feedback"):
                check(fit["models"][other]["value"] <= row["value"]+row["gap"]+1.e-9, "inclusion")
                n += 1
    check(n == fit["nesting"], "all inclusions")
    for group, table in results["groups"].items():
        check(len(table["models"]) == 31 and len(table["contrasts"]) == 30 and table["actors"] == 27,
              "all controls")
        if group != "all":
            missing = bins["cal", group] == 0
            close(int(bins["outer", group][missing].sum()), table["empty"], "empty histories")
        for tag, row in table["models"].items():
            close(row["ce"], -np.log(np.exp(-ETA*np.asarray(row["stages"])).mean())/ETA, "clock")
            check(min(row["losses"]) >= 0. and row["peak"] <= 16.+1.e-10
                  and min(np.diff(row["use"])) >= -1.e-10, "units")
            if group != "all":
                a = np.array(row["units"])
                check(a.shape == (4, len(row["offers"])) and a.min() >= 0. and
                      a.sum(1).max() <= 1.+1.e-10 and len(row["integer"]) == 64, "shares")
                close(a.sum(1) @ C, row["use"][-1], "budget")
            if tag != BASE:
                z = table["contrasts"][tag]
                close(table["models"][BASE]["ce"]-row["ce"], z["delta"], "difference")
                m = z["win"]+z["loss"]
                check(m <= 27 and z["nonworse_and_joint"][-1] <= min(z["win"], *z["nonworse_and_joint"][:4]),
                      "actor outcomes")
                p = min(1., sum(math.comb(m, j) for j in range(min(z["win"], z["loss"])+1))*2.**(1-m))
                close(p, z["p"], "sign")
    all_rows = results["groups"]["all"]
    comp = all_rows["contrasts"]
    current = 0.
    for i, key in enumerate(sorted(CONTRASTS, key=lambda k: comp[k]["p"])):
        current = max(current, min(1., (3-i)*comp[key]["p"]))
        close(comp[key]["holm"], current, "Holm")
    check(len(live["models"]) == 29 and live["elf"] == read("debit-build")["shared"]
          and live["rows"] == 29*all_rows["rows"] and live["stops"] == 4*live["rows"]
          and live["calls"] == 10*live["stops"] and live["coordinates"] == 171*live["stops"]
          and live["timed_calls"] == all_rows["rows"]*25*16, "stream")
    for k, v in live["models"].items():
        close(v["ce"]-all_rows["models"][k]["ce"], v["difference"], "Q24")
        check(v["output"] < 1.e-10 and v["min_cash"] >= 0 and
              abs(v["difference"]) <= max(results["groups"][s]["models"][k]["rounding"]
                                          for s in ("ordinary", "script"))+1.e-10, "execution")
    delta = np.subtract(live["seconds"][BASE], live["seconds"][CONTRASTS[0]])
    diff = live["models"][BASE]["ce"]-live["models"][CONTRASTS[0]]["ce"]
    check(len(delta) == 5 and np.isfinite(delta).all(), "timing")
    print(ev.count, np.median(delta), diff*all_rows["rows"]/np.median(delta))


if __name__ == "__main__":
    verify()
