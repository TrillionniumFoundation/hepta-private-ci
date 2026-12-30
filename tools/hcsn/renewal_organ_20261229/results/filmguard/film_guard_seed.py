"""Reproduce the archived baseline, exposing only integer incidence in memory."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_guard_cost import *

def seed(g,words,items,full):
    check([w for w in words if 'T' in w or 't' in w]==['T','t'],'tag independence')
    rows,fixed,n_tags=residual(full,items,words)
    rows=simplify(rows,fixed)
    scores,p,raw,av,smooth=frac(rows,750)
    lo,v=dual_check(rows,p)
    lo2,v2=dual_check(rows,av)
    check((v,v2)==(raw,smooth),'integer certificate')
    cols=transpose(rows)
    units={e:round((1+q)**.5) for e,q in p.items()}
    a=round_cover(rows,cols,scores,units,.75)
    b=local(rows,cols,a)
    c=triples(rows,cols,b)
    d=neighborhoods(rows,cols,c,scores)
    e=local(rows,cols,d)
    check(all(set(cols[j])&e for j in cols),'initial cover')
    return rows,fixed,e,scores,(av if smooth>=raw else p)
