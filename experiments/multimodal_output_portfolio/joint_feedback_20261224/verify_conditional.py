"""Recheck the published effects of four pressure increments without actor-level data."""
import verify_extension as ev
from verify_extension import check, close, read, sha


def verify():
    fit = read("conditional-freeze")
    derivative = read("conditional-derivative")
    report, live = read("conditional-results"), read("conditional-live")
    old = read("roll-results")
    modes = {"local", "difference", "tangent", "static"}
    for doc in (fit, derivative, report, live):
        for k, v in doc["sources"].items():
            path = "historical_pressure/" + k if doc is fit and k == "INNOVATION.md" else k
            check(sha(path) == v, path)
    check(set(derivative["models"]) == modes and len(fit["models"]) == 24 and
          fit["pinned"] == derivative["pinned"] == read("roll-freeze")["pinned"], "paired model")
    for name, row in derivative["models"].items():
        check(row["lower"] > 0. and row["gradient"] < 1.e-6 and row["inverse"] < 1.e-10
              and (name == "difference" or row["slope_error"] < 1.e-12), "conditional gain")
    for name, r in fit["models"].items():
        check(r["dimensions"] == 4931 and len(r["gradients"]) == 48 and r["replay"] < 1.e-10
              and r["seconds"] > 0. and len(r["table"]) == 64, "fit")
        for row in r["history"].values():
            close(row["value"], sum(z["value"] for z in row["scores"].values())*.5, "training")
    for stage, n, size in (("cal", 8, 512), ("outer", 27, 883)):
        panel = report["panels"][stage]
        ref = old["panels"][stage]["all"]["models"]
        rows = {**ref, **panel["models"]}
        check(panel["actors"] == n and panel["rows"] == size and len(panel["pairs"]) == 66
              and panel["models"].keys() == fit["models"].keys() == live["panels"][stage].keys(),
              "evaluation")
        for tag, item in panel["pairs"].items():
            a, b, risk, seed = tag.split("_")
            close(item["bb"], rows[f"{a}_{risk}_{seed}"]["ce"], "target")
            close(item["aa"], rows[f"{b}_{risk}_{seed}"]["ce"], "control")
            close(item["bb"]-item["aa"], item["delta"], "joint")
            close((item["ba"]-item["aa"]+item["bb"]-item["ab"])*.5, item["content"], "content")
            close(item["content"]+item["amount"], item["delta"], "capital")
            close(item["bb"]-item["ab"]-item["ba"]+item["aa"], item["interaction"], "interaction")
            check(0 <= item["win"] <= n-item["loss"], "panel")
        for key, row in live["panels"][stage].items():
            close(row["ce"]-rows[key]["ce"], row["delta"], "posted")
            close(max(abs(x-y) for x, y in zip(row["date"], rows[key]["stages"], strict=True)),
                  row["max_stage"], "dates")
            check(rows[key]["peak"] <= 16.+1.e-10 and row["seconds"] > 0. and
                  0 <= row["moved"] <= size and len(report["trace"][stage][key]) == 64, "actual")
    check(live["rows"] == (512+883)*24 and live["calls"] == 40*live["rows"]
          and live["stops"] == 4*live["rows"] and live["elf"] == read("debit-build")["shared"], "ledger")
    print(ev.count)


if __name__ == "__main__":
    verify()
