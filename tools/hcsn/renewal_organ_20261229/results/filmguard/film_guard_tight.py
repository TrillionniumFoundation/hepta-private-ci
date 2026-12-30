"""Recompute integer lower certificates on top of the frozen probe benchmark."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_guard_slack import *

def certify(rows,fixed,panel,prices,watch=None):
    original,_=dual_check(rows,prices)
    start=len(fixed)+original
    measured=len(fixed)+len(panel)
    rows,fixed,panel,prices,stats=dissect(rows,fixed,panel,prices)
    low,_=dual_check(rows,prices);component=len(fixed)+low
    if watch:watch('components',component)
    cols=transpose(rows)
    adjusted=clamp(rows,cols,prices)
    check(all(sum(adjusted[e] for e in group)<=1000000 for group in rows.values()),'capacity')
    low,base=dual_check(rows,adjusted)
    check(base==sum(adjusted.values()),'legal projected prices')
    refinements=[bound_small(rows,adjusted,0,15,cut) for cut in (0,50000,100000)]
    lift=max(r['penalty'] for r in refinements)
    lower=len(fixed)+(base+lift+999999)//1000000
    check(start<=component<=len(fixed)+low<=lower<=measured,'certificate ordering')
    return dict(original_lower=start,upper=measured,by_component_lower=component,
       projected_lower=len(fixed)+low,verified_lower=lower,width=measured-lower,
       exact_components=stats,remaining_candidates=len(rows),remaining_terms=len(cols),
       exact_offset=len(fixed),scale=1000000,total_price=base,additional_price=lift,
       alternatives=refinements)

def run(kb,routes,source,watch=None):
    g,words,_,_=load(kb,routes,source);items=edges(g)
    full=matrix(g,words,items,['call'])['call']
    rows,fixed,panel,prices0,prices=seed(g,words,items,full)
    covered=set(e for i in fixed|panel for e in full[i])
    check(len(covered)==133580 and all(set(r)<=covered for r in full.values()),'actual cover')
    if watch:watch('nominal',len(panel|fixed))
    del full,prices0
    return dict(pins=PINS,coverage=len(covered),result=certify(rows,fixed,panel,prices,watch))

if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
