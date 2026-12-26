"""Check the separate recording study using only the published evidence."""
from scipy.stats import binomtest
from av_opt import cases
from verify_extension import read, check, close, sha
import verify_extension as ev

FOCUS = "script_guard_distance_forward"


def verify():
    fit, panel, out, native = map(read, ("novel-freeze", "novel-panel", "novel-results", "novel-native"))
    check(fit["code"] == sha("novel_train.py") and fit["design"] == sha("NOVEL.md")
          and fit["parent"] == sha("av-freeze.json"), "frozen")
    check(out["code"] == sha("novel_eval.py") and panel["code"] == sha("novel_inputs.py")
          and panel["decoder"] == sha("av_extract.py") and out["freeze"] == sha("novel-freeze.json")
          and out["panel"] == sha("novel-panel.json") and out["original"] == sha("av-results.json"),
          "panel")
    check(fit["inputs"]["fits"] == 56 and fit["inputs"]["distinct_early"] == 252
          and panel["actors"] == 27 and panel["rows"] == panel["inputs"] == panel["unseen"] == 405
          and sum(panel["groups"]) == 405 and len(panel["groups"]) == 3, "population")
    base = read("av-freeze")["policies"]
    orig = read("av-results")["groups"]
    names = set(dict(cases()))
    check(len(fit["policies"]) == 108 and names == base.keys(), "grid")
    train = read("av-training")
    for k, z in fit["policies"].items():
        cal, rule, name = k.split("_", 2)
        check(name in names and len(z["table"]) == 64 and len(z["loss"]) == 4
              and z["resource"] <= 16.+1.e-11 and min(z["loss"]) >= -1.e-12, "fit")
        check(z["input"] == (train["train"] if cal == "ordinary" else fit["inputs"]["training"]),
              "OOF predictions")
        check((cal == "ordinary" and rule == "open") == z["reused"] and
              (not z["reused"] or z["table"] == base[name]["table"]), "reused")
        close(z["linear"]+z["correction"], z["gap"], "dual")
        check(0 <= z["gap"] <= fit["worst_gap"] < 2.2e-8, "numeric gap")
    all_names = set(fit["policies"]) | {"ordinary_drop_"+k for k in names}
    full = out["groups"]["intensity"]
    for k, r in out["groups"].items():
        if k == "intensity":
            controls = {j: s["ce"] for j, s in r["policies"].items()}
        else:
            controls = r["controls"]
            close(r["full"]["ce"], controls[FOCUS], "focus")
        check(controls.keys() == all_names and r["unseen"] ==
              (0 if k in ("valid", "test") else r["rows"]), "early support")
        for a in ("script", "ordinary"):
            for size in r[a].values():
                check(len(size) == 4 and sum(size) == r["rows"], "events")
        if k in orig:
            for name in names:
                close(controls["ordinary_open_"+name], orig[k]["policies"][name]["ce"], "old")
            if k != "transfer":
                for tag, ce in controls.items():
                    close(ce, controls["ordinary_open_"+tag.split("_", 2)[-1]], "seen")
        for label, c in r["contrasts"].items():
            left, right = label.split("__")
            close(controls[left] - controls[right], c["delta"], "difference")
            n = c["win"]+c["loss"]
            check(n+c["ties"] == r["actors"] and c["deletion"][0] <= c["deletion"][1], "actors")
            p = binomtest(c["win"], n).pvalue if n else 1.
            close(p, c["two_sided_sign_p"], "sign")
            if "primary_adjusted_p" in c:
                close(min(1., 2*p), c["primary_adjusted_p"], "primary")
    check({t for t, r in full["contrasts"].items() if "primary_adjusted_p" in r} ==
          {FOCUS+"__"+j+"_open_distance_forward" for j in ("ordinary", "script")}, "hypotheses")
    for label, x in full["policies"].items():
        check(x["ce"] <= x["mean"]+1.e-11 and x["mean_resource"] <= x["max_resource"]+1.e-11
              <= 16.+2.e-11 and x["max_q24_utility_error"] < 1.e-6, "cost")
        if "_open_" not in label:
            close(x["loss"][0], full["reference"]["prior"]["loss"][0], "prior protection")
            check(x["first"][0] == x["last"][0] == 0., "text")
        if label.startswith("ordinary_drop"):
            a = full["policies"][label.replace("_drop_", "_open_")]
            check(a["loss"][1:] == x["loss"][1:], "unspent saving")
    count = 135*(144+684+226+405)
    check(count == out["execution"]["first"] == native["rows"] == native["reads"] and
          native["trace"] == out["trace"] and native["shared"] == read("debit-build")["shared"]
          and native["calls"] == 8*count and native["mismatch"] == 0 and
          native["refused_before_read"] == 2*count and native["rejected_late"] == count, "native")


if __name__ == "__main__":
    verify()
    print(ev.count)
