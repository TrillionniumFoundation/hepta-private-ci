"""Check published optimality intervals, numerical controls, settlement and personal comparisons."""
import verify_extension as ev
from verify_extension import check, close, read, sha
from after_paths import FAMILY, NAMES
from after_opt import tasks
from room import workload


def verify():
    fit = read("after-freeze")
    mix = read("after-mix-freeze")
    report = read("after-results")
    native = read("after-live")
    ledger = read("after-ledger")
    kernel = read("room-native")
    for section in (fit, mix, report, native, ledger):
        for k, h in section["sources"].items():
            check(sha(k) == h, k)
    check(set(fit["models"]) == set(dict(tasks())) and fit["jobs"] == 648
          and len(fit["models"]) == 72 and len(mix["models"]) == 24
          and mix["names"] == NAMES and mix["family"] == FAMILY, "study")
    for k, r in fit["models"].items():
        check(len(r["tables"]) == 9 and all(len(s) == 64 for s in r["tables"])
              and r["upper"] >= max(r["value"], r["base"])-1.e-10 and r["prefix"] < 1.e-10
              and r["error"] < 1.e-10 and r["upper"]-r["value"] <= r["peak"]+1.e-10
              and r["peak"] <= r["original_peak"]+1.e-10, "nine fits")
        if "_feedback_" in k:
            check(r["upper"] >= fit["models"][k.replace("_feedback_", "_single_")]["value"]-1.e-10,
                  "contains shared")
        prefix, group, anchor, mode, objective = k.split("_")
        v = report["cal"][group]["policies"]["_".join((anchor, prefix, mode, objective))]
        match = dict(fixed=v["ce"], forward=v["forward"], floor=v["base"]["floor"])
        close(match[objective], r["value"], "training value")
    old = read("cross-mix-freeze")["models"]
    for key, r in mix["models"].items():
        subset, anchor, family, kind = key.split("_")
        for j, z in enumerate((r, r["direction"], r["forced"])):
            check(len(z["x"]) == len(FAMILY[family])-int(j == 2) and min(z["x"]) >= 0., "hold")
            close(sum(z["x"]), 1., "capital")
            close(max(0., z["upper"]-z["value"]), z["gap"], "bound")
            check(z["gap"] < 1.e-8, "resolution")
        check(r["value"] >= r["initial"]-1.e-10 and r["error"] < 1.e-10
              and r["value"] <= r["initial"]+(1.-r["x"][0])*r["forced"]["upper"]+1.e-10,
              "one-sided pressure")
        if family == "prior":
            close(r["value"], old[f"{subset}_{anchor}_excluded_{kind}"]["value"], "old optimum")
        else:
            check(r["upper"] >= mix["models"][key.replace("_all_", "_protect_")]["value"]-1.e-10,
                  "protected subset")
        upper = mix["models"][f"{subset}_{anchor}_all_{kind}"]
        check(upper["upper"] >= r["value"]-1.e-10
              and upper["forced"]["upper"] >= r["forced"]["value"]-1.e-10, "larger class")
    sw = ledger["switch"]
    top = mix["models"]["ordinary_L_all_floor"]
    check(sum(sw["numerators"].values()) == sw["denominator"] and set(sw["numerators"]) <= set(NAMES)
          and 0. < sw["slope"] <= top["forced"]["upper"]+1.e-10, "switch weights")
    for step, value in sw["one_over"].items():
        check(0. < value <= min(top["upper"], sw["slope"]/int(step))+1.e-10, "strict")
    for phase, n, size in (("cal", 8, 512), ("outer", 27, 883)):
        groups = report[phase]
        check(groups["all"]["rows"] == size == groups["ordinary"]["rows"]+groups["script"]["rows"],
              "coverage")
        for group, panel in groups.items():
            check(len(panel["policies"]) == 48 and panel["people"] == n, "scoring")
            for name, v in panel["policies"].items():
                base = panel["anchors"][name[0]]
                close(v["ce"]-base["ce"], v["base"]["delta"], "neural reference")
                if "prior" in v:
                    ref = panel["policies"][name[0]+"_prior_"+name.split("_")[-1]]
                    close(v["ce"]-ref["ce"], v["prior"]["delta"], "previous")
                if "shared" in v:
                    ref = panel["policies"][name.replace("_feedback_", "_single_")]
                    close(v["ce"]-ref["ce"], v["shared"]["delta"], "feedback")
                check(v["peak"] <= 16.+1.e-10 and len(v["losses"]) == len(v["stages"]) == 4, "terms")
                if group != "all":
                    tr = panel["trace"][name]
                    k = tr["protected"]
                    check(v["use"][:k] == base["use"][:k] and v["stages"][:k] == base["stages"][:k]
                          and tr["error"] < 1.e-10 and len(tr["units"]) == 64, "prefix")
    check(native["rows"] == 48*883 and native["stops"] == 4*native["rows"]
          and native["coordinates"] == native["stops"]*171 and native["debits"] == 40*native["rows"]
          and native["room"] == 12*6*4*883 and native["elf"] == read("debit-build")["shared"]
          and native["scale_elf"] == read("room-build")["shared"] == kernel["elf"], "deployment")
    check(kernel["index"] == sha("room-build.json") and kernel["source"] == sha("native_room.py")
          and kernel["mismatches"] == 0 and kernel["histories"] == 16384
          and len(workload()["cases"]) == kernel["cases"], "room")
    check(set(native["models"]) == set(ledger["models"]) == set(report["outer"]["all"]["policies"]),
          "coverage")
    for name, z in native["models"].items():
        row = report["outer"]["all"]["policies"][name]
        close(z["ce"]-row["ce"], z["delta"], "joint")
        k = report["outer"]["script"]["trace"][name]["actual"]
        check(z["scale"] == (4*883*(4-k) if k else 0) and z["lower"] >= 0 and z["output"] < 1.e-10
              and abs(z["delta"]) <= 1.e-10+max(report["outer"][s]["trace"][name]["rounding"]
                                                for s in ("ordinary", "script")), "HIA")
        q = ledger["models"][name]
        close(z["ce"]-ledger["anchors"][name[0]+"_hold"], q["delta"], "native margin")
        check(0 <= q["over_micro"] <= q["win"] <= 27-q["loss"] and 0 <= q["under_micro"] <= q["loss"]
              and 0 <= q["simultaneous"] <= q["win"] and 0 <= q["changed"] <= 883, "actors")
        if q["changed"] == 0:
            check(q["units"] == q["win"] == q["loss"] == 0 and q["delta"] == 0., "no change")
    print(ev.count)


if __name__ == "__main__":
    verify()
