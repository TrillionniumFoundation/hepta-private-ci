"""Reconcile text protection, early delivery cost, empirical bounds and HIA evidence."""
from hashlib import sha256
import json
import math
from stable import workload
from verify_extension import check, close, read, sha
from verify_exit import comparison
import verify_extension as ev


def verify():
    fit, result, live, baseline = [read(k) for k in ("stable-freeze", "stable-results", "stable-live",
                                                     "exit-results")]
    for doc in (fit, result, live):
        for k, v in doc["sources"].items():
            check(sha(k) == v, k)
    build = read("stable-build")
    cases = (json.dumps(workload(), separators=(",", ":"))+"\n").encode()
    check(build["source"] == sha("stable.hia") and build["workload"] == sha256(cases).hexdigest()
          and build["shared"] == live["elf"] and build["backend"] == "hia-direct" and
          build["installation"] == read("quarter-build")["installation"] and
          not build["adopted"] and build["core_admitted"] and not build["llvm"]
          and not build["external_assembler"] and [(d["claim"], d["status"]) for d in build["checks"]] ==
          [("core_admission", "proved"), ("encoding_check", "proved"), ("lowering_refinement", "proved")],
          "native gate")
    check(fit["rows"] == 512 and live["rows"] == result["rows"] == 883 and
          live["debit"] == read("debit-build")["shared"] and live["cases"] == 136+7*8192,
          "panel")
    visits = debits = count = 0
    for name, rows in live["models"].items():
        for policy, v in rows.items():
            check(v["rows"] == (1 if name.startswith("lookup") else 3)*4*883 == sum(v["delivery"]) and
                  v["mismatches"] == 0 and v["content"] < 1.e-10 and v["seconds"] > 0. and
                  v["steps"] == sum((i+1)*q for i, q in enumerate(v["delivery"])) and
                  v["paid"] == 4*v["steps"] and v["gates"] <= v["steps"], "actual")
            if policy == "675":
                check(v["gates"] == 0 and v["delivery"] == [v["rows"]//4]*4, "no voluntary")
            visits += v["gates"]
            debits += v["paid"]
            count += v["rows"]
    check(count == 236644 and visits == live["gates"] == 136709 and debits == live["paid"] == 2066016,
          "complete execution")
    check(set(fit["models"]) == set(result["models"]) == {"0", "1", "4"}, "fees")
    for fee, models in fit["models"].items():
        check(len(models) == len(result["models"][fee]) == 6, "balanced")
        for name, specs in models.items():
            outer = result["models"][fee][name]
            scores = outer["measures"]
            old = baseline["models"][fee][name]["measures"]
            cap = outer["maximum"]
            check(0 <= cap[0] <= cap[1]+1.e-10 <= cap[2]+2.e-10 <= 1.5+3.e-10, "hindsight")
            for label, fit_row in specs.items():
                close(max(0., fit_row["upper"]-fit_row["lower"]), fit_row["gap"], "gap")
                for j, index in (("lower", 1), ("upper", 0)):
                    close(-4*math.log(fit_row[j]), fit_row["gain"][index], "value")
                check(fit_row["gap"] < 1.e-9 and fit_row["upper"] <= 1.+1.e-10, "bound")
                if "evaluated" in fit_row:
                    check(fit_row["evaluated"][0] <= fit_row["upper"]+1.e-10 and
                          fit_row["evaluated"][1] >= fit_row["lower"]-1.e-10, "independent ratio")
                m = scores[label]
                support = fit_row.get("support", [(fit_row.get("policy"), 1.)])
                close(sum(p for _, p in support), 1., "root")
                close(sum(p*live["models"][name][str(k)]["saved"] for k, p in support),
                      m["saved"], "actual saves")
                close(sum(m["delivered"]), 1., "termination")
                close(m["saved"], 1.5-sum(j*v for j, v in enumerate(m["delivered"])), "updates")
                check(m["saved"] <= cap[1]+1.e-10 and m["saved"] >= -1.e-10, "maximum")
                comparison(m["vs_continue"], m, scores["continue"])
                close(m["exact"], old["continue"]["exact"], "unchanged whole strings")
                close(m["characters"], old["continue"]["characters"], "unchanged bytes")
                close(m["cost"], (m["observation"]+m["production"])/256., "internal charges")
                for k in ("frame", "motion", "energy", "frame_brier", "motion_brier", "energy_brier"):
                    check(0 <= m[k] <= 1., "per-head metric")
            close(scores["continue"]["ce"], old["continue"]["ce"], "baseline")
            close(outer["unguarded"]["ce"], old["robust"]["ce"], "unprotected")
            alternatives = {"fixed": scores["fixed_robust"], "unguarded": outer["unguarded"],
                            "independent": scores["independent"],
                            "L": result["models"][fee]["leak_fixed"]["measures"]["robust"]}
            for k, s in outer["pairs"].items():
                if k == "mix_over_pure":
                    comparison(s, scores["mixed"], scores["robust"])
                else:
                    comparison(s, scores["robust"], alternatives[k])
            check(scores["robust"]["vs_continue"]["lower"] > 0., "conditional empirical sign")
    print(ev.count)


if __name__ == "__main__":
    verify()
