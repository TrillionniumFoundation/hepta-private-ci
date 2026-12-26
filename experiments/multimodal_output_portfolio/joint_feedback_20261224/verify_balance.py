"""No-media cross-checks for constrained allocations, ties and actor refits."""
from verify_extension import read, sha, check, close, ROOT
import verify_extension as ev


def pair(z, change):
    close(z["delta"], change, "paired")
    check(0 <= z["win"]+z["loss"] <= 7 and z["delete_one"][0] <= z["delete_one"][1], "owners")


def reference(x):
    vals = [*x["quality"], x["ce"]]
    for a, b, d, r in zip(vals, x["reference"], x["absolute"], x["relative"], strict=True):
        close(a-b, d, "absolute")
        close((a-b)/(1-b), r, "relative")
    close(x["minimum"], min(x["relative"]), "min relative")
    pair(x["change"], x["absolute"][-1])
    check(x["mean_use"] <= x["peak"]+1.e-10 <= 16.+2.e-10, "peak")


def guard():
    data = read("guard-inputs")
    z = read("guard-freeze")
    out = read("guard-results")
    check(data["prior"] == sha("forward-results.json") and data["source"] == sha("forward-inputs.json")
          and z["source"] == sha("guard-inputs.json") and z["anchor"] == sha("forward-freeze.json")
          and out["freeze"] == sha("guard-freeze.json"), "history")
    names = {f"{kind}_{lock}_{floor}" for kind in z["counts"]
             for lock in ("fixed", "open", "text", "other") for floor in ("free", "mean", "person")}
    check(len(names) == 108 and names == z["models"].keys() == out["models"].keys(), "guard")
    for d, n in ((z, 29), (out, 28)):
        for sizes in d["counts"].values():
            check(sum(sizes) == n and min(sizes) >= 0 and len(sizes) == 4, "bins")
    for name in names:
        fit = z["models"][name]
        check(len(fit["file"]) == 64 and 0 <= fit["solver"]["gap"] < 2.e-8, "global gap")
        close(fit["solver"]["value"], fit["train"]["ce"], "criterion")
        for r, d in ((fit["train"], z["baseline"]), (out["models"][name], out["baseline"])):
            check(r["use"] <= r["max_use"]+1.e-10 <= 16.+2.e-10, "funds")
            close(r["billed"], 1.+(r["use"]-1.)/16., "charge")
            pair(r["delta"], r["ce"]-d["ce"])
            for x, y, delta in zip(r["quality"], d["quality"], r["improvement"], strict=True):
                close(x-y, delta, "heads")
        if name.endswith("_mean"):
            check(min(fit["train"]["improvement"]) >= -1.e-8, "population floor")
        if name.endswith("_person"):
            check(min(fit["train"]["minimum"]) >= -1.e-8, "individual floor")


def balance():
    z, out = read("balance-freeze"), read("balance-results")
    check(z["source"] == sha("guard-inputs.json") and z["anchor"] == sha("forward-freeze.json")
          and out["freeze"] == sha("balance-freeze.json"), "source")
    check(len(z["files"]) == 36 and z["models"].keys() == z["files"].keys()
          == out["models"].keys(), "policies")
    for name, x in z["models"].items():
        check(0 <= x["solver"]["gap"] <= 2.e-8, "floor gap")
        close(x["solver"]["value"], x["minimum"], "maximin", 1.e-8)
        reference(x)
        reference(out["models"][name])
    check(sum(r["strict"] for r in out["models"].values()) == 15, "positive policies")
    return out


def ties(parent):
    z, out = read("tie-freeze"), read("tie-results")
    check(z["origin"] == sha("balance-freeze.json") and out["parent"] == sha("balance-results.json")
          and out["freeze"] == sha("tie-freeze.json") and
          z["different"] == out["different"] == {"plain": 0, "phase": 0}, "ties")
    check(len(z["models"]) == 24 and len(out["models"]) == 30, "tie controls")
    for x in z["models"].values():
        u = x["solver"]
        check(0 <= u["gap"] < 1.e-7 and u["slack"] >= -1.e-8, "secondary gap")
        reference(x["training"])
    for name, x in out["models"].items():
        reference(x["test"])
        if name.endswith("_base"):
            close(x["test"]["ce"], parent["models"][name[:-5]+"_open_0"]["ce"], "original")
        d = x["stability"]
        check(0 <= d["individual_success"] <= 7 and 0 <= d["deleted_success"] <= 7,
              "deletions")


def refit():
    inputs = read("refit-inputs")
    init, fit, out = map(read, ("refit-initial", "refit-freeze", "refit-results"))
    check(inputs["baseline"] == read("guard-inputs")["training"] and
          init["source"] == fit["source"] == sha("refit-inputs.json") and
          fit["initial"] == sha("refit-initial.json") and out["freeze"] == sha("refit-freeze.json"),
          "refit chain")
    check(len(init["rows"]) == len(fit["rows"]) == len(out["evaluation"]) == 8, "folds")
    for t, r in zip(fit["rows"], out["evaluation"], strict=True):
        check(t["mismatches"] == r["mismatches"] == 0, "direct event")
        check(len(r["models"]) == 16 and 0 <= t["shared"]["gap"] < 1.e-7, "reference")
        for v in t["views"].values():
            for fitrow in v["solver"].values():
                check(0 <= fitrow["gap"] < 1.e-7, "polished")
        for name, d in r["models"].items():
            close(d["ce"]-d["reference"][-1], d["delta"][-1], "refit CE")
            pair(d["pair"], d["delta"][-1])
            if name.startswith("phase_direct_"):
                close(d["ce"], r["models"][name.replace("_direct", "")]["ce"], "direct CE")


if __name__ == "__main__":
    guard()
    ties(balance())
    refit()
    print(ev.count)
