"""Empirical information limits for shared prefix-only policies.

Labels are used for post-hoc lower bounds. This does not fit, serialize, or
run a predictor. In particular the file does not emit an oracle policy.
"""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import argparse
import json

import check_october
import trace804 as bench

HERE = Path(__file__).resolve().parent


def samples(panel):
    usable = [r for r in panel if r["targets"]]
    values = []
    for r in usable:
        prior = list(r["history"])
        w = F(1, len(usable)*len(r["targets"]))
        for event in r["targets"]:
            visible = bench.visible(prior, event["created_at"])
            bits = tuple(bench.label(x) for x in visible)
            bench.require(len(bits) >= 8, "missing context")
            values.append((bits,bench.label(event),w))
            prior.append(event)
    bench.require(sum(w for _,_,w in values)==1, "normalization")
    return values


def limits(observations, key):
    # Each value holds failures, successes and their equal-repository masses.
    table = defaultdict(lambda:[0,0,F(0),F(0)])
    for bits, y, w in observations:
        row = table[key(bits)]
        row[y] += 1
        row[2+y] += w
    count = len(observations)
    successes = sum(y for _,y,_ in observations)
    failures = count - successes
    # covered failures -> minimum FP among all choices of alarmed groups.
    frontier = {0:0}
    for f,s,_,_ in table.values():
        if f:
            merged = frontier.copy()
            for tp,fp in frontier.items():
                merged[tp+f] = min(merged.get(tp+f,count+1),fp+s)
            frontier = merged
    bench.require(frontier[failures] == sum(s for f,s,_,_ in table.values() if f), "zero-miss frontier")
    stats = dict(groups=len(table), mixed_groups=sum(bool(s*f) for f,s,_,_ in table.values()),
                 min_brier_macro=float(sum(a*b/(a+b) for _,_,a,b in table.values())),
                 min_brier_micro=float(sum(F(f*s, f+s) for f,s,_,_ in table.values())/count),
                 zero_miss_min_FP=frontier[failures],
                 zero_miss_min_FPR=frontier[failures]/successes,
                 max_TP_at_FPR_pct={pct:max(tp for tp,fp in frontier.items() if 100*fp<=pct*successes)
                                    for pct in (0,1,5,10,20,50)})
    for c in (1,5):
        empirical_min = sum(min(s,c*f) for f,s,_,_ in table.values())
        bench.require(empirical_min == min(fp+c*(failures-tp) for tp,fp in frontier.items()),
                      "decision envelope")
        stats[f"cost{c}"] = {"min_total_FP_plus_cFN":empirical_min,
                            "min_cost_macro":float(sum(min(b,c*a) for _,_,a,b in table.values()))}
    return stats


def review(panel):
    values = samples(panel)
    all_ok = [y for bits,y,_ in values if all(bits[-8:])]
    result = dict(events=len(values),failures=sum(1-y for _,y,_ in values),
                  previous_eight_success={"n":len(all_ok),"failures":sum(1-y for y in all_ok),
                                          "successes":sum(all_ok)})
    previous = None
    for name,key in (("last8",lambda x:x[-8:]),("last16",lambda x:x[-16:]),("full",lambda x:x)):
        row = limits(values,key)
        if previous is not None:
            for item in ("min_brier_micro","min_brier_macro","zero_miss_min_FP"):
                bench.require(row[item]<=previous[item], "information refinement")
        result[name]=previous=row
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    args = parser.parse_args()
    path = HERE/"OCTOBER_PANEL.json"
    panel_sha = json.loads((HERE/"OCTOBER_RESULTS.json").read_bytes())["data"]
    bench.pinned(path,panel_sha)
    historical = json.loads(bench.pinned(args.root/"INPUT.json", bench.PANEL))
    fresh = check_october.read_data(path)
    result = dict(scope="Empirical post-hoc lower bounds only, labels used for analysis",
                  original=review(historical),new_sources=review(fresh),
                  sources={"original":bench.PANEL,"new":panel_sha,"script":bench.digest(Path(__file__).read_bytes())})
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
