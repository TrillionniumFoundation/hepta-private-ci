"""Investigate whether anonymous five-feature scores can express the empirical read rule."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

county_dir, output = map(Path, sys.argv[1:])
sys.path.insert(0, str(county_dir.resolve()))
from county import CountyCorpus, profile

corpus = CountyCorpus()
train = [corpus.amount[c[k]] for c in corpus.cases if c["fold"]=="train" for k in ("first","second")]
counts = Counter(train)
bins = {lo:{v:n for v,n in counts.items() if lo<=v<=lo+399} for lo in sorted({v//400*400 for v in counts})}
def error_mass(x,lo,direction,first_on_tie,counts):
    if not counts:counts={v:1 for v in range(lo,lo+400)}
    higher = direction=="higher"
    mid = 2*lo+399
    assert 2*x!=mid
    stop_first = (2*x>mid)==higher
    def known_wins(v):
        if v==x:return first_on_tie
        return (x>v)==higher
    return sum(n for v,n in counts.items() if known_wins(v)!=stop_first),sum(counts.values())

witnesses=[]
attempts=0
for lo,frequencies in bins.items():
    if sum(frequencies.values())<20:continue
    for x in sorted(frequencies):
        if not lo<x<lo+399:continue
        for direction in ("higher","lower"):
            a,tot=error_mass(x,lo,direction,True,frequencies);b,t=error_mass(x,lo,direction,False,frequencies)
            attempts+=1;assert tot==t
            if (5*a>tot)!=(5*b>tot):
                witnesses.append({"lo":lo,"x":x,"direction":direction,"bin_n":tot,"tie_wins_error_mass":a,
                                  "tie_loses_error_mass":b,"tie_count":frequencies[x]})
    # The same measured x is valid on either ordering of legal distinct object IDs.
groups=defaultdict(list)
cases, obs=profile(corpus,"test")
for c in cases:
    k=c["id"];a,b=corpus.initial[k]["observations"];x,lo=a["lower"],b["lower"]
    m,n=error_mass(x,lo,c["direction"],a["object_id"]<b["object_id"],bins.get(lo,{}))
    feature=tuple(obs[k]["features"])
    groups[feature].append({"case_id":k,"read":5*m>n,"first_on_tie":a["object_id"]<b["object_id"],
                            "error_mass":m,"total":n})
mixed=[]; cross_pairs=miss=0
for feature,rows in groups.items():
    y=sum(r["read"] for r in rows);z=len(rows)-y
    cross_pairs+=y*z;miss+=min(y,z)
    if y*z:mixed.append({"features":list(feature),"rows":rows})
report={"kind":"retrospective teacher-identifiability audit, no measured new calls or fitting","n_training_counterfactual_profiles":attempts,
        "n_changed_cost_actions_under_tie_priority":len(witnesses),"counterfactual_witnesses":witnesses,
        "heldout_cases":len(cases),"distinct_heldout_feature_vectors":len(groups),"observed_mixed_count":len(mixed),"observed_mixed_groups":mixed,
        "observed_cross_action_identical_feature_pairs":cross_pairs,"maximum_exact_empirical_actions_matched_using_only_five_features":len(cases)-miss}
output.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
