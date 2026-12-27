"""Archive mixtures. Exact two-order hull dual and piecewise price rays."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import resource
import sys
from .prices import QUOTAS,HERE,SILENCE,panel,check


def menus():
    for topic,values in panel():
        rows=values.tolist()
        for amount,safe in product(("exact","upto"),("free","safe")):
            good=[i for i in range(SILENCE) if (amount=="upto" or sum(QUOTAS[i//12])==12)
                  and (safe=="free" or not (rows[0][i][1] or rows[1][i][1]))]
            rivals=[i for i in good if 0 in QUOTAS[i//12]]+[SILENCE]
            for method in ("primary","all"):
                candidates=[i for i in good if min(QUOTAS[i//12]) and (method=="all" or i%12==11)]
                yield "/".join((topic,amount,safe,method)),rows,candidates,rivals


def envelope(lines):
    # Nondecreasing slopes. Each entry stores the leftmost coordinate
    # where its line is maximal, with the first extending to -infinity.
    by_slope={}
    for idx,a,b in lines:
        if b not in by_slope or a>by_slope[b][0]:
            by_slope[b]=(a,idx)
    stack=[]
    for slope,(gain,key) in sorted(by_slope.items()):
        while stack:
            start,j,old,rate=stack[-1]
            crossing=F(old-gain,slope-rate)
            if start is None or crossing>start:
                break
            stack.pop()
        stack.append((crossing if stack else None,key,gain,slope))
    return stack


def zero(values,candidates,rivals):
    highest=[max(d[j][0] for j in rivals) for d in values]
    prof={i:(values[0][i][0]-highest[0],values[1][i][0]-highest[1]) for i in candidates}
    lines=envelope((i,b,a-b) for i,(a,b) in prof.items())
    grid={F(0),F(1)}|{v for v,_,_,_ in lines if v and 0<v<1}
    cap,p=min((max(F(b)+t*m for _,_,b,m in lines),t) for t in grid)
    tight=[i for i,(a,b) in prof.items() if a*p+b*(1-p)==cap]
    possible=[i for i in tight if min(prof[i])==cap]
    if possible:
        play=[[possible[0],"1"]]
    else:
        i=next(i for i in tight if prof[i][0]>prof[i][1])
        j=next(i for i in tight if prof[i][1]>prof[i][0])
        a,b=prof[i]
        c,d=prof[j]
        alpha=F(d-c,a-b+d-c)
        play=[[i,str(alpha)],[j,str(1-alpha)]]
    check(min(sum(F(w)*prof[i][d] for i,w in play) for d in range(2))==cap)
    return dict(value=str(cap),forward=str(p),strategy=play)


def clip(lo,hi,line):
    a,b=line
    if b>0:
        lo=max(lo,F(-a,b))
    elif b<0:
        hi=min(hi,F(-a,b))
    elif a<=0:
        return None
    return (lo,hi) if lo<hi else None


def at(line,x):
    return line[0]+line[1]*x


def determinant(a,b,c,d,lo,hi):
    # Forward and reverse differences are (a,b) and (c,d).
    square=a[1]*d[1]-b[1]*c[1]
    linear=a[1]*d[0]+a[0]*d[1]-b[1]*c[0]-b[0]*c[1]
    constant=a[0]*d[0]-b[0]*c[0]
    knots=[lo,hi]
    if square<0:
        v=F(-linear,2*square)
        if lo<v<hi:
            knots.append(v)
    return max((((k*square)+linear)*k+constant,k) for k in knots)


def lines_for(axis,table,indices):
    return {i:(table[i][0],-table[i][axis+2] if axis<6 else -table[i][3]-table[i][4])
            for i in indices}


def rays(values,candidates,rivals,axis):
    lines=[lines_for(axis,t,candidates+rivals) for t in values]
    knots={F(0)}
    for side in lines:
        pieces=envelope((j,*side[j]) for j in rivals)
        knots.update(t for t,*_ in pieces if t and t>0)
        check(pieces[-1][-1]==0)
    grid=sorted(knots)
    summary=dict(pieces=len(grid),pairs=0,max_det=None,solution=None)
    # Cover a nonempty terminal interval. Thereafter both rival envelopes
    # are flat and all candidate utilities are nonincreasing.
    for lo,hi in zip(grid,grid[1:]+[grid[-1]+1]):
        chosen=[max(rivals,key=lambda j:at(t[j],(lo+hi)/2)) for t in lines]
        forward=[]
        reverse=[]
        for i in candidates:
            a,b=[(t[i][0]-t[j][0],t[i][1]-t[j][1]) for t,j in zip(lines,chosen)]
            fa=clip(lo,hi,a)
            rb=clip(lo,hi,b)
            if fa and rb:
                check(max(fa[0],rb[0])>=min(fa[1],rb[1]))
            if fa:
                forward.append((i,a,b,*fa))
            if rb:
                reverse.append((i,a,b,*rb))
        for i,a,b,l,r in forward:
            for j,c,d,t,u in reverse:
                low=max(l,t)
                high=min(r,u)
                if low>=high:
                    continue
                val,x=determinant(a,b,c,d,low,high)
                summary["pairs"]+=1
                if summary["max_det"] is None or val>F(summary["max_det"]):
                    summary["max_det"]=str(val)
                if val>0:
                    p,q,s,z=[at(line,x) for line in (a,b,c,d)]
                    check(p>0 and z>0 and s<=0 and q<=0)
                    first=(z-s)/(p-q+z-s)
                    win=first*p+(1-first)*s
                    check(win==first*q+(1-first)*z and win>0)
                    summary["solution"]=[str(x),i,j,str(first),str(win)]
                    return summary
    return summary


def analyze(out):
    reference=json.loads((HERE/"prices.json").read_bytes())["results"]
    start,cpu=perf_counter_ns(),process_time_ns()
    report={}
    for key,values,candidates,rivals in menus():
        check(len(candidates)==reference[key]["candidates"] and len(rivals)==reference[key]["rivals"])
        if not candidates:
            report[key]=None
            continue
        check(F(reference[key]["upper"])<0)
        baseline=zero(values,candidates,rivals)
        controls=None if F(baseline["value"])>0 else [rays(values,candidates,rivals,j) for j in range(7)]
        report[key]=dict(free=baseline,axes=controls)
        print(key,baseline["value"],"zero positive" if controls is None else
              [(j,x["solution"]) for j,x in enumerate(controls) if x["solution"]],flush=True)
    with (out/"mix.json").open("x") as f:
        print(json.dumps(report,sort_keys=True,separators=(",",":")),file=f)
    with (out/"mix_runtime.json").open("x") as f:
        print(json.dumps(dict(cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-start,
                              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),sort_keys=True),file=f)


if __name__=="__main__":
    analyze(Path(sys.argv[2]))
