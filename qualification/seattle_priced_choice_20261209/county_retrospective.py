"""Reanalyse retained county outcomes; no new retrieval, fitting, or Seattle data.

Usage: PYTHONPATH=.../scripts python county_retrospective.py COUNTY_PUBLICATION OUTPUT
"""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from hepta_cells.component_types import digest
from hepta_cells.priced_choice import PricedIntervalChoiceCell, ReadPrice, ValuePrior

county_dir, destination = map(Path, sys.argv[1:])
sys.path.insert(0, str(county_dir.resolve()))
from county import CountyCorpus

def read(name):
    return json.loads((county_dir / name).read_text())

def compare(left, right, cases):
    groups = sorted({c["state"] for c in cases})
    by_group = {s: [0,0] for s in groups}
    strata = {}
    for c in cases:
        k = c["id"]
        a, b = left[k], right[k]
        dc = int(a["correct"]) - int(b["correct"])
        dr = int(a["read"]) - int(b["read"])
        by_group[c["state"]][0] += 5 * dc - dr
        by_group[c["state"]][1] += 1
        key = ("both_read" if a["read"] else "both_stop") if a["read"] == b["read"] else ("left_only_read" if a["read"] else "right_only_read")
        s = strata.setdefault(key, Counter())
        s.update(n=1, correct_delta=dc, read_delta=dr, utility_fifth_units=5*dc-dr,
                 wins=int(5*dc>dr),losses=int(5*dc<dr),stop_changes=int(a["stop"]!=b["stop"]))
    val, n = np.array([by_group[s] for s in groups]).T
    draws = np.random.default_rng(8265902).integers(len(groups), size=(5000,len(groups)))
    return {"utility_delta":float(val.sum()/(5*n.sum())),"strata":strata,
            "state_cluster_ci95":np.percentile(val[draws].sum(axis=1)/(5*n[draws].sum(axis=1)), [2.5,97.5]).tolist()}

def main():
    sourcehash={name:sha256((county_dir/name).read_bytes()).hexdigest() for name in ("cases.json","county-source.tsv","observed-decisions.json","county.py")}
    corpus = CountyCorpus()
    original = read("observed-decisions.json")
    cases = [c for c in corpus.cases if c["fold"]=="test"]
    training = [corpus.amount[c[key]] for c in corpus.cases if c["fold"]=="train" for key in ("first","second")]
    assert len(training)==294 and len(cases)==143
    counts = sorted(Counter(training).items())
    definitions = {"empirical":tuple(counts),"uniform":()}
    policies,summary = {},{}
    for name, points in definitions.items():
        prior = ValuePrior(corpus.domain, digest([name,[list(point) for point in points]]), points)
        for stop_rule in ("map","midpoint"):
            cell = PricedIntervalChoiceCell(corpus.domain,digest("retrospective-county-comparison"),prior,ReadPrice(1,5),stop_rule)
            rows = {}
            for c in cases:
                k,a,b = c["id"],c["first"],c["second"]
                observed = corpus.initial[k]; decision = cell.decide(observed)
                lo,hi = (observed["observations"][1][f] for f in ("lower","upper"))
                support = [v for v in training if lo<=v<=hi] if name=="empirical" else []
                if not support:support = list(range(lo,hi+1))
                x = corpus.amount[a]
                def wins(value):
                    if x == value:return min(a,b)
                    return a if (x>value)==(c["direction"]=="higher") else b
                mass = Counter(wins(v) for v in support)
                total = len(support)
                if stop_rule=="midpoint":
                    stop = original["never"][k]["choice"]
                else:
                    stop = min((a,b),key=lambda obj:(-mass[obj],obj))
                need_read = 5*(total-mass[stop])>total
                assert stop==decision["stop_object_id"] and need_read==(decision["action"]=="read_exact")
                assert Fraction(total-mass[stop],total)==Fraction(decision["gain_numerator"],decision["gain_denominator"])
                actual = wins(corpus.amount[b])
                assert actual==original["always"][k]["choice"]
                rows[k]={"read":need_read,"correct":need_read or stop==actual,"stop":stop,"initial_correct":stop==actual}
                if name=="uniform" and stop_rule=="midpoint":assert need_read==original["uniform"][k]["read"]
            ident=name+"_"+stop_rule
            policies[ident]=rows
            nread=sum(r["read"] for r in rows.values()); nc=sum(r["correct"] for r in rows.values())
            summary[ident]={"read":nread,"correct":nc,"would_stop_correct":sum(r["initial_correct"] for r in rows.values()),
                           "corrected_by_read":sum(r["read"] and not r["initial_correct"] for r in rows.values()),
                           "unnecessary_reads":sum(r["read"] and r["initial_correct"] for r in rows.values()),
                           "utility":(nc-nread/5)/len(rows)}
    comparisons = {}
    for a,b in (("empirical_map","empirical_midpoint"),("uniform_map","uniform_midpoint"),("empirical_map","uniform_map"),("empirical_midpoint","uniform_midpoint")):
        comparisons[a+"_minus_"+b]=compare(policies[a],policies[b],cases)
    assert summary["empirical_midpoint"]["correct"]==141 and summary["empirical_midpoint"]["read"]==49
    out = {"design":"post-outcome analysis of retained county archive from #8272; no Seattle rows, new sampling, owner calls, or refitting",
           "source_sha256":sourcehash,"cases":len(cases),"prices":[1,5],"reported_cases_not_independent":True,
           "panels":summary,"paired":comparisons}
    destination.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":main()
