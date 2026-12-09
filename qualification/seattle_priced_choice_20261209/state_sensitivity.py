"""Measure leave-one-development-state sensitivity at the original fixed price."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys
from hepta_cells.component_types import digest
from hepta_cells.priced_choice import ReadPrice, ValuePrior, PricedIntervalChoiceCell

county_dir, output = map(Path, sys.argv[1:])
sys.path.insert(0, str(county_dir.resolve()))
from county import CountyCorpus,read

corpus = CountyCorpus()
cases = [c for c in corpus.cases if c["fold"]=="test"]
training = defaultdict(list)
for case in corpus.cases:
    if case["fold"]=="train":
        training[case["state"]].extend(corpus.amount[case[key]] for key in ("first","second"))
assert len(training)==26 and len(cases)==143
always = read(county_dir/"observed-decisions.json")["always"]
states = sorted(training)
def sources(excluded):
    return sorted(v for group,values in training.items() if group!=excluded for v in values)

def choices(excluded):
    values = sources(excluded)
    prior = ValuePrior(corpus.domain,digest(["county-training-frequency",excluded,values]),tuple(sorted(Counter(values).items())))
    cell=PricedIntervalChoiceCell(corpus.domain,digest("posthoc-county-state-sensitivity"),prior,ReadPrice(1,5),"map")
    actions={}
    for c in cases:
        k=c["id"];v=cell.decide(corpus.initial[k]);paid=v["action"]=="read_exact"
        gold=always[k]["choice"]
        actions[k]={"action":v["action"],"object":v["object_id"],"stop":v["stop_object_id"],
                    "gain":Fraction(v["gain_numerator"],v["gain_denominator"]),"mode":v["support_mode"],
                    "correct":paid or gold==v["object_id"]}
    return actions

standard=choices(None)
per_group={};ranges={k:[v["gain"],v["gain"]] for k,v in standard.items()}
switch={};stop_changes=Counter();all_switches=0
for state in states:
    current=choices(state)
    npaid=sum(v["action"]=="read_exact" for v in current.values());correct=sum(v["correct"] for v in current.values())
    changed_reads=changed_actions=fallback=0
    for k,v in current.items():
        p=standard[k]
        switch_read=v["action"]!=p["action"]
        switch_action=switch_read or v["object"]!=p["object"]
        fallback+=v["mode"]=="uniform_ticks"
        ranges[k]=[min(ranges[k][0],v["gain"]),max(ranges[k][1],v["gain"])]
        changed_reads+=switch_read;changed_actions+=switch_action
        if v["stop"]!=p["stop"]:stop_changes[k]+=1
        if switch_action:
            row=switch.setdefault(k,{"full_action":p["action"],"full_object":p["object"],"changed_states":[],"fallback_changes":0})
            row["changed_states"].append(state)
            row["fallback_changes"]+=p["mode"]!=v["mode"]
            all_switches+=1
    per_group[state]={"retained_training_measurements":len(sources(state)),"reads":npaid,"correct":correct,
                      "utility":float(Fraction(5*correct-npaid,5*len(cases))),"different_read_decisions":changed_reads,
                      "different_first_actions":changed_actions,"uniform_fallback_calls":fallback}
for k,v in switch.items():
    v["gain_range"]=[str(val) for val in ranges[k]]
    v["standard_gain"]=str(standard[k]["gain"])
    v["other_possible_stopping_answers_n_deletions"]=stop_changes[k]

out={"kind":"posthoc leave-one-development-state sensitivity; 26 correlated deletions of one prior; no new cohort or owner calls",
     "full":{"reads":sum(v["action"]=="read_exact" for v in standard.values()),"correct":sum(v["correct"] for v in standard.values())},
     "stable_first_action_cases":len(cases)-len(switch),"n_full_cases":len(cases),"switch_cases":switch,"total_first_action_changes":all_switches,
     "cases_with_any_potential_stop_change":len(stop_changes),"n_deletion_studies":len(states),"by_deleted_state":per_group,
     "min_max":{k:[min(r[k] for r in per_group.values()),max(r[k] for r in per_group.values())]
                for k in ("reads","correct","utility","different_read_decisions","different_first_actions","uniform_fallback_calls")}}
output.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
