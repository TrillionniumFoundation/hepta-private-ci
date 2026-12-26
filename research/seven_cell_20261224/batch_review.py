"""Recompute outcome gates from the aggregate task and panel records."""
from fractions import Fraction
import json
from pathlib import Path

from batch_score import LOCK,NAMES
from batch_view import DOMAINS,TEACHERS,controls
from room_data import check,digest
from site_data import read,HERE


def compare(r,hits,false,macro):
    return r["complete"]>hits and r["false"]<=false and r["macro"]>=macro


def run():
    controls()
    parents=read(HERE/"batch_parent.json")
    check(digest((HERE/"batch_parent.json").read_bytes())==
          "3aed156ce9a630054d810e8a717ce6385114877c00c607c79d54a3c5df983957","upstream")
    prior=read(HERE/"batch_reference.json")
    meta=read(HERE/"batch_lock.json")
    scores=read(HERE/"batch_scores.json")
    check(digest((HERE/"batch_lock.json").read_bytes())==scores["lock"]==LOCK and
          all(digest((HERE/("batch_"+s+".py")).read_bytes())==meta[s] for s in ("view","fit")),"locked fit")
    cases={}
    for name in DOMAINS:
        parent=parents["domains"][name]
        m=scores["domains"][name]
        train=meta["domains"][name]
        ref=prior[name]
        n=ref["test"]
        check(set(m["pooled"])==set(NAMES) and
              sum(r["steps"] for r in train["training"]["sources"].values())==ref["train"],"training")
        for k,r in m["pooled"].items():
            for source in TEACHERS:
                q=m["panels"][source][k]
                history=parent["prior"][source]
                check(all(q[z]==history[z] for z in ("steps","tasks","calls","parallel")),"same cases")
            check(all(v==sum(m["panels"][s][k][z] for s in TEACHERS)
                      for z,v in r.items() if z not in ("tasks","macro","macro_fraction")),"same counts")
            for q in (r,*(m["panels"][s][k] for s in TEACHERS)):
                check(float(Fraction(*q["macro_fraction"]))==q["macro"] and
                      q["detected"]+q["false"]==q["declared"] and
                      q["first_hit"]+q["later_hit"]==q["complete"]<=q["detected"]<=q["parallel"] and
                      q["first"]+q["later"]==q["parallel"] and
                      q["repeat"]<=q["complete"]<=q["call_exact"]<=q["calls"],"method counts")
            limit=m["limits"]["plain" if k=="plain" else "shape"]
            check(r["steps"]==n and r["complete"]<=limit["multi_upper"] and
                  r["correct"]<=limit["all_exact_upper"] and
                  (r["false"] or r["complete"]<=limit["zero_false_upper"]),"feature bound")
        main=m["pooled"]["copy"]
        head=m["pooled"]["shape"]
        base=parent["paired"]
        diag=ref["threshold"]
        check(main["macro"]==diag["full_macro"] and m["pooled"]["list"]["complete"]==diag["matching"] and
              (diag["zero_false_max"]>0)==(diag["positive_max_q20"]>diag["null_max_q20"]),"integer separator")
        cases[name]=dict(against_previous=compare(main,base["parallel"],base["false"],base["macro"]),
                         against_same_input=compare(main,head["complete"],head["false"],head["macro"]),
                         macro_gain=main["macro"]-base["macro"],threshold_upper=diag["zero_false_max"])
    def total(field):
        return sum(s["pooled"]["copy"][field] for s in scores["domains"].values())
    return dict(details=cases,passed=all(t["against_previous"] for t in cases.values()),
                same_info_passed=all(t["against_same_input"] for t in cases.values()),
                ordered=total("complete"),false=total("false"),parallel=total("parallel"),
                steps=total("steps"),roundings=sum(r["checked_roundings"] for domain in meta["domains"].values()
                                                for r in domain["models"].values()))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
