"""Validate the message-channel brackets and compare refits on the four external panels."""
import numpy as np
from noisy_fit import GRID, WIDTH, name, decide, limits
from noisy_opt import combine
from av_opt import ETA
from clock_opt import induced, at_clock
from verify_extension import read, check, close, sha
import verify_extension as ev


def verify():
    data, fit, previous, out = map(read, ("hint-freeze", "noisy-freeze", "hint-results", "noisy-results"))
    for k, v in fit["sources"].items():
        check(sha(k) == v, "input binding")
    check(out["evaluator"] == sha("noisy_eval.py") and out["parent"] == sha("hint-results.json")
          and out["frozen"] == sha("noisy-freeze.json"), "design")
    for subset, table in fit["results"].items():
        base = data["subsets"][subset]
        target = np.array(base["7"]["target"])
        stages = np.stack([base[k]["ce"] for k in ("7", "8")])
        a, b = limits(table)
        check((a, b) == tuple(fit["boxes"][subset]) and b-a < WIDTH, "limits")
        for tag, z in table.items():
            rate = z["rate"]
            check(tag == name(rate) and len(z["table"]) == 64 and decide(z) == z["decision"], "label")
            check(z["upper"] >= z["low"] and z["upper"] >= z["fixed"]-1.e-9, "bounds")
            values, beta = combine(np.array(z["stages"]), rate)
            close(min(values-target), z["low"], "margin")
            close(min(combine(stages, rate)[0]-target), z["fixed"], "retained")
            if rate == 0.:
                continue
            close(z["slack"]+z["smooth"]+z["slope"], z["gap"], "support")
            close(z["high"]-z["low"], z["gap"], "numerical gap")
            p = np.array(z["prices"])
            check(abs(p.sum()-1.) < 1.e-10 and p.min() >= 0., "prices")
            close(p @ z["raw"]-z["low"], z["slack"], "active")
            hi = z["high"]
            if "independent" in z:
                response = z["independent"]
                coeff = beta*p
                advantage, cap = 0., 0.
                for part in response["solutions"]:
                    i = part["index"]
                    mass = coeff[i].sum()
                    close(mass, part["mass"], "response probability")
                    law = induced(coeff[i]/mass, np.array(z["stages"][i]))
                    check(abs(law-part["law"]).max() < 1.e-11, "independent price")
                    cap += mass*(part["gain"]+part["gap"])
                    advantage += mass*part["gain"]
                close(advantage, response["weighted_gain"], "gain")
                close(cap, response["weighted_upper"], "second support")
                offset = np.log(p @ np.exp(ETA*(np.array(z["raw"])-z["low"])))/ETA
                close(response["offset"], offset, "offset")
                hi = min(hi, max(z["low"], z["low"]+cap+offset))
            close(z["upper"], hi, "bound")
    check(fit["common"] == [min(a) for a in zip(*fit["boxes"].values())], "common box")
    for k, panel in out["panels"].items():
        prior = previous["groups"][k]
        best = np.array(prior["reference"])
        old = np.stack([prior["states"][m]["ce"] for m in ("7", "8")])
        check(set(panel["results"]) == {name(t) for t in (*GRID, fit["common"][0])}, "score grid")
        for z in panel["results"].values():
            val = combine(np.array(z["stages"]), z["rate"])[0]
            orig = combine(old, z["rate"])[0]
            close(min(val-best), z["minimum"], "held-out rate")
            close(at_clock(val, np.full(4, .25)), z["uniform"], "held-out mixture")
            close(min(orig-best), z["old_minimum"], "parent rate")
            close(at_clock(orig, np.full(4, .25)), z["old_uniform"], "parent mixture")
            check(z["win"]+z["loss"] <= panel["actors"] and z["deletion"][0] <= z["deletion"][1]
                  and z["peak"] <= 16.+1.e-10, "held-out participants")


if __name__ == "__main__":
    verify()
    print(ev.count)
