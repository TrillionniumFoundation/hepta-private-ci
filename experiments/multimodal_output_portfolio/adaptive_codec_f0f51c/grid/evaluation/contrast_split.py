"""Separate the change in model from the change in policy on the same speakers."""

import argparse
import os
from pathlib import Path

import numpy as np

import holdout as h
import outcome_table as market
import report
import score
import settle


def matched(base,people,cases):
    draws=market.resamples(len(people))
    hp=[settle.primary(base,p[0],p[2]) for p in cases]
    fixed=[settle.primary(base,p[1],p[2]) for p in cases]
    reoptimized=[settle.primary(base,p[1],p[3]) for p in cases]
    a,b,c=[report.pool(base,people,x,draws) for x in (hp,fixed,reoptimized)]
    result={
        "model_at_HP":report.contrast(a,b),
        "routing_on_HS":report.contrast(b,c),
        "overall":report.contrast(a,c),
    }
    for col in ("value","samples","stats"):
        gap=(a[col]-c[col])-((a[col]-b[col])+(b[col]-c[col]))
        if abs(gap).max()>1e-12:
            raise ArithmeticError("contrast splitting")
    return result


def run(home,workspace):
    h.locked(home,workspace)
    record=h.validate_plan(workspace)
    confirm=h.rg.sha(workspace/"policies.json")
    results=h.read(workspace/"results.json")
    if results["policy_digest"]!=confirm:
        raise ValueError("different plan")
    base,_=score.load(workspace,"final","base",confirm)
    cases=[]
    word="17HS"
    for s in h.SEEDS:
        left,right=str(s)+"HP",str(s)+"HS"
        exp=record["plans"][left]["market"]
        cmp=record["plans"][right]["market"]
        hp,_=score.load(workspace,"final",left,confirm)
        hs,_=score.load(workspace,"final",right,confirm)
        pi=market.marginal(record["counts"],exp)
        assigned=market.marginal(record["counts"],cmp)
        goal=np.eye(9)[[0,0,1,1]]
        if not np.array_equal(pi,goal) or np.array_equal(assigned,goal)!=(right!=word):
            raise ArithmeticError("preannounced allocation")
        cases.append((hp,hs,exp,cmp))
    result=matched(base,h.rg.c.GROUPS["final"],cases)
    if result["overall"]!=results["methods"]["market"]["differences"]["HS"]:
        raise ValueError("different contrast")
    result.update(
        parent=h.rg.sha(workspace/"results.json"),fields=list(settle.CORE),
        all_HP_equal_handwritten_color_rule=True,
    )
    digest=h.save(workspace/"same_policy.json",result)
    print(digest,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("home",type=Path)
    p.add_argument("workspace",type=Path)
    os.umask(0o077)
    run(**vars(p.parse_args()))
