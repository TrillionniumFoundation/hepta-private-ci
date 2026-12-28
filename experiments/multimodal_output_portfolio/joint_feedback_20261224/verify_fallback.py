"""Recount historical outcomes and controlled contrasts using only standard Python."""
import json
from pathlib import Path
from math import comb, log
from verify_ewt import sha, read, check


def verify():
    mix = read("ewt-blend.json")
    bench = read("ewt-blend-eval.json")
    cache = read("fallback-offer.json")
    live = read("fallback-live.json")
    scores = read("fallback-results.json")
    old = read("bounded-results.json")
    for row in (mix, cache, live, scores):
        check(all(sha(k) == v for k, v in row["sources"].items()))
    check(bench["source"] == sha("ewt-blend.json") and abs(mix["kl"]+log(mix["floor"])) < 1.e-12)
    for v in mix["arms"].values():
        check(v["max_gap"] < 1.e-6 and len(v["weights"]) == 4)
        for a in v["weights"]:
            check(len(a) == 8 and all(abs(sum(r)-1.) < 1.e-12 and min(r) >= 0 for r in a))
    check(max(row["difference"] for row in cache["stages"]) < 1.e-12)
    seen = paid = 0
    tests = []
    for stage, n, persons in (("cal", 512, 8), ("outer", 883, 27), ("rav0", 1440, 24), ("rav1", 1440, 24)):
        for b in ("leak", "centered"):
            records = live["panels"][stage][b]
            for h in ("neural", "adaptive"):
                for s in (6101, 6102, 6103):
                    r = records[f"{h}_{s}"]
                    check(r["deliveries"] == n*28 and r["difference"] < 1.e-10 and sum(r["served_per_arm"]) == n*4)
                    ticks = sum((j+1)*k for j, k in enumerate(r["served_per_arm"]))
                    check(r["calls"] == 28*ticks)
                    paid += r["calls"]
                    seen += r["deliveries"]
                tab = scores["panels"][stage][b][h]
                check(set(tab["models"]) == set(live["arms"]))
                prev = old["panels"][stage][b]["results"]["new_"+h]
                initial = tab["models"]["original"]
                for k, name in (("bounded", "4"), ("exp", "exp")):
                    check(abs(initial[k]["known"]-prev["scores"][name]["known"]) < 1.e-8)
                    for tag, m in tab["models"].items():
                        check(m["charges"] == initial["charges"] and 0 <= m["exact"] <= m["char"] <= 1+1.e-12)
                        expected = 1.-sum(m["losses"])/8.-max(m["losses"])/2.-sum(m["charges"])
                        check(m["mean"] <= expected+1.e-10)
                        if tag == "original":
                            continue
                        lo, hi = m[k]["same_law_loss_delta"]
                        check(lo <= hi+1.e-10)
                        pair = tab["paired"][tag+"_"+k]
                        check(abs(pair["ce"]-(m[k]["known"]-initial[k]["known"])) < 1.e-10)
                        if hi < -1.e-10:
                            check(pair["ce"] > 0.)
                        if lo > 1.e-10:
                            check(pair["ce"] < 0.)
                        v, w = pair["wins"], pair["losses"]
                        check(v+w <= persons and pair["p"] ==
                              min(1., 2.*sum(comb(v+w, j) for j in range(min(v,w)+1))/(2**(v+w))))
                        if stage != "cal":
                            tests.append(pair)
    check(seen == live["totals"]["deliveries"] and paid == live["totals"]["calls"])
    check(len(tests) == scores["family"] == 144)
    adj = 0.
    for i, row in enumerate(sorted(tests, key=lambda r: r["p"])):
        adj = max(adj, min(1., row["p"]*(144-i)))
        check(abs(row["holm"]-adj) < 1.e-14)
    print(seen, paid, len(tests))


if __name__ == "__main__":
    verify()
