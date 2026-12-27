"""Fast check of the bounded-influence experiments using aggregate records."""
import math
from verify_extension import read, check, close
from verify_rebalance import table, sources, receipt, holm, BODIES, STAGES
import verify_extension as ev


def verify():
    fit, paid, results = [read("bounded-"+k) for k in ("freeze", "live", "results")]
    for doc in (fit, paid, results):
        sources(doc)
    baseline = read("rebalance-freeze")["models"]
    old = read("rebalance-results")["corpora"]
    check(fit["ratio"] == 4 and paid["elf"] == read("debit-build")["shared"], "contract")
    for body in BODIES:
        for tag, r in fit["models"][body].items():
            table(r)
            before = baseline[body][tag]["x"]
            check(all(x[5] == z[5] for x, z in zip(before, r["x"], strict=True)) and
                  max(abs(i-j) for x, z in zip(before, r["x"]) for i, j in zip(x, z)) < .00471, "control")
    total, calls, tests = 0, 0, []
    for s, (n, people) in STAGES.items():
        for body in BODIES:
            records = paid["panels"][s][body]
            check(len(records) == 12, "plans")
            for rec in records.values():
                receipt(rec, n)
                total += sum(rec["served"])
                calls += rec["calls"]
            t = results["panels"][s][body]
            check(len(t["results"]) == 9, "matched comparisons")
            for tag, r in t["results"].items():
                check(r["minimum"] <= r["mean"]+1.e-10 and min(r["by_head"]+r["fees"]) >= 0., "raw scores")
                for kind, v in r["scores"].items():
                    check(v["ce"][0] <= v["ce"][1]+1.e-10 and v["ce"][0] <= v["known"]+1.e-10 and
                          1.-1.e-9 <= v["effective"] <= n+1.e-9 and v["relative"] <= 1.+1.e-9, "criterion")
                    if kind != "exp":
                        k = int(kind)*math.exp(.96)
                        close(v["minimum_relative"], 4.*k/(k+1.)**2, "support ratio")
                        check(v["relative"] >= v["minimum_relative"]-1.e-10 and
                              v["top"] <= v["maximum"]+1.e-10, "bounded marginal")
                        if s.startswith("rav"):
                            close(v["maximum"], k/(n-1+k), "cap")
                            close(v["relative"], v["effective"]/n, "equal weights")
                    elif not tag.startswith("new_"):
                        close(v["known"], old[s]["models"][body+"_"+tag]["known"], "unchanged", 1.e-8)
            for k, d in t["paired"].items():
                tag, rate = k.split("_")
                a, b = [t["results"][v]["scores"][rate] for v in ("new_adaptive", tag)]
                close(d["known"], a["known"]-b["known"], "nominal")
                close(d["adverse"], a["ce"][0]-b["ce"][0], "robust")
                check(d["wins"]+d["losses"] <= people and s != "cal", "independent viewers")
                tests.append(d)
    holm(tests, 24)
    check(total == paid["served"] == 410400 and calls == paid["calls"] == 3335616, "debits")
    print(ev.count)


if __name__ == "__main__":
    verify()
