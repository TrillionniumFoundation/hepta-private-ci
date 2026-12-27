"""Check action feedback, deadlines and settlement evidence without media or weights."""
from itertools import product

from verify_extension import read, check, sha, close
from verify_balance import pair
import verify_extension as ev


def native(d, calls):
    z = d["native"]
    check(z["native"] == calls == z["nodes"]*2 and max(z["errors"]) < 1.e-11 and
          z["min_eigen_floor"] > 0., "regression")


def endogenous():
    fit, out, h = map(read, ("endo-freeze", "endo-results", "endo-native"))
    check(fit["anchor"] == sha("forward-freeze.json") and fit["inputs"] == sha("guard-inputs.json")
          and fit["frozen"] == sha("forward-inputs.json") and fit["build"] == sha("downside-build.json")
          and fit["seed"] == 33025 and fit["steps"] == [0, 4, 16, 32], "source")
    check(out["freeze"] == sha("endo-freeze.json") and out["prior"] == sha("balance-results.json")
          and out["primary"] == "phase_forward_balanced_action", "control")
    for r in (fit, out):
        native(r, 896)
        check(max(r["check"]) < 2.e-10, "derivative")
    check(max(out["causal"]) < 1.e-8 and max(out["causal"][:2]) < 1.e-12, "causality")
    designs = product(("phase", "residual"), ("forward", "fixed"),
                      ("balanced", "direct"), ("action", "zero"))
    keys = {"_".join(z) for z in designs}
    check(keys == fit["models"].keys() == out["models"].keys() == out["comparisons"].keys(), "grid")
    parent = read("balance-results")["models"]["phase_open_0"]
    close(parent["reference"][-1], out["anchor"], "anchor")
    for k in sorted(keys):
        hist = fit["models"][k]["history"]
        test = out["models"][k]
        check(set(hist) == set(test) == set(map(str, fit["steps"])), "steps")
        for step, train in hist.items():
            a = test[step]
            check(len(train["file"]) == 64 and max(train["peak"], a["peak"]) <= 16.+1.e-11
                  and a["mean_use"] <= a["peak"]+1.e-11, "resources")
            used = 1.+sum(c*(x+y) for c, x, y in zip([4, 8, 8, 16], a["a"], a["b"], strict=True))
            close(used, a["mean_use"], "accounting")
            pair(a["vs_anchor"], a["ce"]-out["anchor"])
            pair(out["comparisons"][k][step], out["models"][out["primary"]][step]["ce"]-a["ce"])
            close(a["vs_balanced"], a["ce"]-parent["ce"], "balanced comparison")
            close(a["grid"], a["ce"], "integer", 1.e-8)
            for x, y, d in zip(a["quality"], parent["reference"][:4], a["difference"], strict=True):
                close(x-y, d, "head delta")
        if k.startswith("phase"):
            for z in (hist["32"], test["32"]):
                proof = z["independent"]
                check(proof["coordinates"] == 12474 and max(proof["grad"], proof["forward"]) < 1.e-11,
                      "reference")
    changes = fit["models"][out["primary"]]["history"]["32"]["changes"]
    for group, n in (("adapter", 12304), ("body", 28), ("head", 142)):
        check(sum(v for k, v in changes.items() if k.startswith(group+".")) == n, "updated")
    check(out["trace"] == h["trace"] and h["shared"] == read("debit-build")["shared"]
          and h["rows"] == out["execution"]["first"] == h["reads"] == 16*4*28 and
          h["calls"] == 8*h["rows"] and h["mismatch"] == 0, "replay")


def money(a, i):
    close(a["average"], a["early"] + a["late"] + 1.-i/4., "fee")
    close(a["price"], 1.-i/4.+(a["early"]+a["late"])/16., "price")
    close(a["early"], .75*a["requested"], "actual")
    check(a["average"] <= a["peak"]+1.e-10 <= 16.+2.e-10 and a["ce"] <= a["mean"]+1.e-11,
          "cost and risk")


def confirmation():
    fit, out, price = map(read, ("fill-freeze", "fill-results", "fill-price"))
    check(fit["source"] == sha("guard-inputs.json") and out["trained"] == sha("endo-freeze.json")
          and out["freeze"] == price["source"] == sha("fill-freeze.json")
          and out["panel"] == sha("balance-results.json"), "inputs")
    native(out, 4656)
    check(len(fit["models"]) == len(out["models"]) == 120 and len(price["models"]) ==
          len(out["comparisons"]) == 24, "count")
    for kind, i, risk in product(("phase", "plain", "shock4"), range(4), ("fixed", "neutral")):
        prefix = f"{kind}_{i}_{risk}"
        base = out["models"][prefix+"_full"]["ce"]
        refs = {}
        for style in ("single", "preset", "confirmed", "cue", "full"):
            name = prefix+"_"+style
            row, test = fit["models"][name], out["models"][name]
            money(row["train"], i)
            money(test, i)
            s = row["solver"]
            check(0. <= s["gap"] <= 1.e-8, "joint gap")
            close(s["value"], row["train"]["ce" if risk == "fixed" else "mean"], "utility")
            if style != "full":
                refs[style] = name
            if style == "full":
                r = price["models"][name]
                check(r["branches"] == 8 and 0 <= r["active"] <= 8 and r["ties"] == 0 and
                      r["weighted"] <= r["gaps"]+1.e-12 and r["actual"] <= r["gaps"]+1.e-12 and
                      r["gaps"] <= 7.36e-14 and r["maximum"] <= 1.75e-5, "shadow price")
        refs["plain"] = f"plain_{i}_{risk}_full"
        refs["neutral"] = f"{kind}_{i}_neutral_full"
        for k, v in refs.items():
            pair(out["comparisons"][prefix][k], base-out["models"][v]["ce"])
        if kind == "phase" and risk == "fixed":
            t = out["transfer"][str(i)]
            for m in ("neural", "shared"):
                money(t[m], i)
                pair(t[m]["vs_full"], t[m]["ce"]-base)
            pair(t["paired"], t["neural"]["ce"]-t["shared"]["ce"])
    check(sum(v["active"] for v in price["models"].values()) == 117, "active branches")


def settlement():
    a, b, z = map(read, ("fill-trace", "settle-build", "settle-results"))
    check(a["freeze"] == sha("fill-freeze.json") and b["source"] == sha("settle.hia") and
          b["core_admitted"] and not b["adopted"] and b["backend"] == "hia-direct"
          and not b["llvm"] and not b["external_assembler"], "build")
    check(z["image"] == b["shared"] and z["debit"] == read("debit-build")["shared"] and
          z["trace"] == a["trace"] and a["training"]+a["evaluation"] == a["settled"] ==
          z["rows"] == 23940 and z["mismatch"] == 0, "image")
    check(z["early"] == a["early"] == 10260 and z["reads"] == z["rows"]-z["early"] and
          a["swapped_invalid"] == z["invalid_swaps"] == 1254 and a["error"] < 1.e-8 and
          z["rejected_before_read"] == z["settle_calls"] == 4*z["rows"] and
          z["debit_calls"] == 4*(z["rows"]+z["reads"]), "paths")


if __name__ == "__main__":
    endogenous()
    confirmation()
    settlement()
    print(ev.count)
