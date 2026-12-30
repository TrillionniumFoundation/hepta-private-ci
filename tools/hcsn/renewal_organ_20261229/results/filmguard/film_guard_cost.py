"""Bounds for individual calls on the original frozen graph."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_guard_shared import *
from film_guard_fractional import *

def solve(g,words,items,full,progress=None):
    check([w for w in words if 'T' in w or 't' in w]==['T','t'],'tag independence')
    rows,fixed,n_tags=residual(full,items,words)
    n_raw=len(fixed)
    rows=simplify(rows,fixed)
    if progress:progress('reduced',len(rows),len(fixed))
    scores,prices,raw,averaged,smoothed=frac(rows,750)
    low,v=dual_check(rows,prices)
    low2,v2=dual_check(rows,averaged)
    check(raw==v and smoothed==v2,'integer dual replay')
    lower=len(fixed)+max(low,low2)
    if progress:progress('lower',lower)
    cols=transpose(rows)
    units={e:round((1+v)**.5) for e,v in prices.items()}
    a=round_cover(rows,cols,scores,units,.75)
    b=local(rows,cols,a)
    c=triples(rows,cols,b)
    if progress:progress('exchange',len(fixed)+len(c))
    d=neighborhoods(rows,cols,c,scores)
    e=local(rows,cols,d)
    panel=fixed|e
    if progress:progress('upper',len(panel))
    check(lower<=len(panel) and all(set(cols[j])&e for j in cols),'cost')
    info=dict(candidates=len(full),separate_tags=n_tags,with_unique=n_raw,
              fixed=len(fixed),remaining=len(rows),remaining_terms=len(cols),
              packing_scaled=raw,smoothed_scaled=smoothed,scale=1000000,
              lower=lower,upper=len(panel),unclosed=len(panel)-lower,
              primal_steps=[len(fixed)+len(t) for t in [a,b,c,d,e]])
    return info,panel

def run(kb,routes,source,progress=None):
    g,words,_,_=load(kb,routes,source)
    items=edges(g)
    probes=matrix(g,words,items,['call'])['call']
    info,panel=solve(g,words,items,probes,progress)
    chk=audit_panel(g,words,items,'call',probes,panel)
    return dict(pins=PINS,fixed_call=info,panel=chk)

if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
