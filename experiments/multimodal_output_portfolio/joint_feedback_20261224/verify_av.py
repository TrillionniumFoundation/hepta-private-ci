"""Reconcile public panel, optimization, evaluation and native execution summaries."""
import math
from scipy.stats import binomtest
from av_opt import cases
import verify_extension as ev
from verify_extension import check, close, read, sha


def test_flow(d, n):
    check(d["rows"] == n and min(d["min_mass"], 1) >= 0. and
          max(d["mass_error"], d["split_error"]) < 1.e-12, "boundary")


def verify():
    origin = read("av-replay")
    panel, train, lock, scores, native = map(read, ("av-prefix", "av-training", "av-freeze",
                                                  "av-results", "av-native"))
    m = origin["reproduction"]
    check(sum(s["records"] for s in m.values()) == 2062 and
          sum(s["bytes"] for s in m.values()) == 680980358 and
          all("digests" in s["matched"] for s in m.values()), "source")
    check(panel["rows"] == [1008, 144, 684, 226] and panel["people"] == [56, 8, 27, 27] and
          panel["originals"] == sum(panel["rows"])+panel["defects"] == 2064
          and panel["prefixes_checked"] == 2*2062 and panel["short"] == 0, "rows")
    check(panel["shape"]["x"] == [2062, 8, 111] and panel["shape"]["y"] == [2062, 171],
          "four views")
    check(train["prefixes"] == lock["prefix"] == sha("av-prefix.json") and
          train["source"] == sha("av_data.py") and lock["inputs"] == sha("av-training.json")
          and scores["freeze"] == sha("av-freeze.json") and scores["code"] == sha("av_eval.py"),
          "binding")
    for file, digest in lock["locked"].items():
        check(sha(file) == digest, "code")
    check(train["actors"] == 56 and train["folds"] == 7 and len(train["scale"]) == 4 and
          min(train["scale"]) > 0, "training")
    test_flow(train["check"], 1008)
    for sizes in train["groups"].values():
        check(sizes == [252]*4, "train bins")
    registry = dict(cases())
    policies = lock["policies"]
    check(len(policies) == 27 and registry.keys() == policies.keys(), "roster")
    for name, r in policies.items():
        check(len(r["table"]) == 64 and 1. <= r["resource"] <= 16.+1.e-10, "decision")
        close(min(u["gap"] for u in r["rounds"]), r["gap"], "choice")
        for u in r["rounds"]:
            close(u["correction"] + u["linear"], u["gap"], "support")
            check(0. <= u["correction"] <= u["tau"]*math.log(4.)/2.+1.e-12 and
                  u["linear"] >= 0., "mixture")
        if name.endswith("fixed"):
            close(r["ce"], r["value"], "train risk")
    close(lock["worst_gap"], max(r["gap"] for r in policies.values()), "worst gap")
    check(lock["worst_gap"] <= 2.e-8, "training precision")
    total = 0
    for i, k in enumerate(("valid", "test", "transfer"), 1):
        panel_i = scores["groups"][k]
        n = panel["rows"][i]
        m = panel["people"][i]
        check((panel_i["rows"], panel_i["actors"]) == (n, m), "size")
        test_flow(panel_i["check"], n)
        for sizes in panel_i["groups"].values():
            check(sum(sizes) == n and len(sizes) == 4 and min(sizes) >= 0, "occupancy")
        table = panel_i["policies"]
        check(table.keys() == policies.keys() and len(panel_i["contrasts"]) == 50, "comparisons")
        for name, r in table.items():
            total += n
            check(r["max_q24_utility_error"] < 3.e-7 and 1. <= r["mean_resource"]
                  <= r["max_resource"]+1.e-10 <= 16.+2.e-10, "budget")
            cost = 1. + sum(c*(a+b) for c, a, b in zip((4, 8, 8, 16), r["first"], r["last"]))
            close(cost, r["mean_resource"], "expected resource")
            check(r["ce"] <= r["mean"]+1.e-12 and r["forward"] <= r["mean"]+1.e-12, "risk")
            close(r["value"], r[dict(forward="forward", fixed="ce", neutral="mean")
                                  [registry[name][-1]]], "target")
            mean_sum = 4. - sum(a/b for a, b in zip(r["loss"], train["scale"], strict=True))
            close(r["mean"], mean_sum/8.+r["worst"]/2.-(1.+(cost-1.)/16.)/256., "net")
            if name.startswith("early"):
                check(not any(r["last"]), "no late content")
                close(r["ce_without_observation_fee"], r["ce"]+1./256, "avoidable charge")
        for tag, r in panel_i["contrasts"].items():
            a, b = (table[name] for name in tag.split("__"))
            close(r["delta"], a["ce"]-b["ce"], "contrast")
            for x, y, delta in zip(a["loss"], b["loss"], r["loss_change"], strict=True):
                close(x-y, delta, "loss")
            check(r["win"]+r["loss"]+r["ties"] == m and r["deletion"][1] >= r["deletion"][0]
                  and r["all_four_and_ce"] <= m, "participants")
            t = r["win"]+r["loss"]
            prob = binomtest(r["win"], t).pvalue if t else 1.
            close(prob, r["two_sided_sign_p"], "sign")
            if k == "transfer" and tag.split("__")[1] in ("single_forward", "raw_feedback_forward") \
                    and tag.startswith("hx_feedback_forward__"):
                close(r["primary_adjusted_p"], min(1., 2*prob), "two primary tests")
    check(total == scores["execution"]["first"] == native["rows"] == native["reads"] == 28458 and
          native["trace"] == scores["trace"] and native["shared"] == read("debit-build")["shared"]
          and native["calls"] == 8*total and native["mismatch"] == 0 and
          native["refused_before_read"] == 2*total and native["rejected_late"] == total, "HIA")


if __name__ == "__main__":
    verify()
    print(ev.count)
