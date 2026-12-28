"""Public consistency of timing, paired controls, content interventions and live receipts."""
import verify_extension as ev
from verify_extension import check, close, read, sha


def verify():
    fit, proof = read("roll-freeze"), read("roll-derivative")
    report, live = read("roll-results"), read("roll-live")
    base = read("condition-freeze")["models"]
    bodies = ("leak", "roll", "half", "linearized", "noqueue")
    for section in (fit, proof, report, live):
        for key, value in section["sources"].items():
            check(sha(key) == value, key)
    check(fit["pinned"] == proof["pinned"] and len(fit["models"]) == 30
          and set(proof["checks"]) == set(bodies), "network arms")
    for body, test in proof["checks"].items():
        check(test["initial"] < 1.e-11 and test["gradient"] < 2.e-6 and test["inverse"] < 1.e-10
              and test["reference"] < 1.e-11 and test["restored"] and test["rejected"], "flow test")
    for key, r in fit["models"].items():
        check(len(r["gradients"]) == 48 and r["replay"] < 1.e-10 and r["dimensions"] == 4931
              and len(r["table"]) == 64 and r["seconds"] > 0., "training")
        for t, s in r["history"].items():
            close(s["value"], sum(z["value"] for z in s["scores"].values())*.5, "objective")
            if key.startswith("leak"):
                close(s["value"], base["scaled_table_"+key]["history"][t]["value"], "trajectory")
                check(r["control"] < 1.e-10, "all prior weights")
    for stage, n, total in (("cal", 8, 512), ("outer", 27, 883)):
        panel = report["panels"][stage]
        control = live["panels"][stage]
        main = panel["all"]
        check(main["rows"] == total == panel["ordinary"]["rows"]+panel["script"]["rows"]
              and main["actors"] == n and len(control) == 36 and set(control) == set(main["models"]),
              "eligibility")
        for key, entry in main["models"].items():
            body, objective, seed = key.split("_")
            check(body in (*bodies, "hx") and objective in ("fixed", "forward")
                  and seed in ("6101", "6102", "6103"), "matrix")
            for s in ("ordinary", "script"):
                row = panel[s]["models"][key]
                check(row["error"] < 1.e-10 and row["peak"] <= 16.+1.e-10, "reconstruction")
            pair = main["risk"][body+"_"+seed]
            close(main["models"][f"{body}_forward_{seed}"]["ce"]-
                  main["models"][f"{body}_fixed_{seed}"]["ce"], pair["delta"], "criterion")
            if body != "leak":
                a = main["exchange"][key]
                close(a["ll"], main["models"][f"leak_{objective}_{seed}"]["ce"], "leak")
                close(a["rr"], entry["ce"], "both")
                close(a["rr"]-a["ll"], a["leak"]["delta"], "joint")
                close(a["rr"]-main["models"][f"hx_{objective}_{seed}"]["ce"], a["hx"]["delta"], "hx")
                close((a["rl"]-a["ll"]+a["rr"]-a["lr"])/2., a["content"], "proposal")
                close(a["rr"]-a["ll"], a["amount"]+a["content"], "effort")
                close(a["rr"]-a["lr"]-a["rl"]+a["ll"], a["interaction"], "exchange")
            z = control[key]
            close(z["ce"]-entry["ce"], z["delta"], "posted")
            close(max(abs(u-v) for u, v in zip(z["stages"], entry["stages"], strict=True)),
                  z["max_stage"], "delivered dates")
            check(0 <= z["moved"] <= total and z["seconds"] > 0. and z["units"] >= 0, "times")
    check(live["rows"] == (883+512)*36 and live["stops"] == live["rows"]*4
          and live["calls"] == 10*live["stops"] and live["elf"] == read("debit-build")["shared"], "HIA")
    print(ev.count)


if __name__ == "__main__":
    verify()
