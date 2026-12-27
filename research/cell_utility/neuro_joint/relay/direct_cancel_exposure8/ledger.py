"""Compare moment-based forecasts, exact observed charges and conditional service units."""
from ..direct_repeated.study import check
from ..direct_cancel_shift8.score import (UNIT,BYTE,READ,FACTOR,Q,SCOPES,
                                  BASE_IDS,PRIMARY_ID)
from ..direct_cancel_shift8.rows import TAGS,ARMS
from .clock import PERIODS,clock,CELLS,ORDERS,PANELS
from .risk import LAWS,Distribution,prior,floor,risk,shift,synchronization,SCALE


INDICES = [i for i,v in enumerate(ARMS) if v[-1]=="direct"]+[len(TAGS)-1]
ROUTES = [TAGS[i] for i in INDICES]
LOCAL = TAGS.index("ring/0/8/direct")
RING = TAGS.index("ring/8/0/direct")


def cross(h,distribution,first,second):
    # Scale squared bias, categorical variance and the finite-population correction
    # to the same denominator. Test the two signed differences algebraically.
    p,n,a = h
    k,q,v = first[:3]
    original = p,n,n
    t,u = first[-1],second[-1]
    correction = 0 if distribution.law=="iid" else distribution.cov[0]
    den = k*k*n*n
    d = sum((k*i-n*j)**2 for i,j in zip(p,q,strict=True))-correction*k*n*n
    variance = (v+correction)*k*n*n
    m0,m1 = risk(h,first)
    x0,x1 = risk(h,second)
    y0,y1 = risk(original,second)
    z,w = shift(a,n,u,d,variance)
    check((x0*y1-y0*x1)*den*w==z*x1*y1,"prior effect")
    z,w = synchronization(a,t,u,d,variance)
    check((m0*x1-x0*m1)*den*w==z*m1*x1,"remote effect")
    return (z>0)-(z<0)


def calculate(rows,order,priors,audit,law):
    taps,receipt = clock(rows,order)
    check(receipt=={k:audit[k] for k in receipt},"clock")
    groups = {p:Distribution(audit["classes"][p],law) for p in PERIODS}
    prepared = {p:[[prior(priors[c][model][p],cap) for model,k,cap,m in ARMS if m=="direct"]
                    for c in CELLS] for p in PERIODS}
    losses = [0]*len(ROUTES)
    signs = [0,0,0]
    for p,c,counts in taps:
        lawset = groups[p]
        data = {0:lawset.exposure(c,[v if i==c else 0 for i,v in enumerate(counts)]),
                8:lawset.exposure(c,counts)}
        for j,idx in enumerate(INDICES[:-1]):
            _,period,_,_ = ARMS[idx]
            losses[j] += floor(prepared[p][c][j],data[period])
        if law!="stratified":
            value = cross(prepared[p][c][INDICES.index(PRIMARY_ID)],lawset,data[0],data[8])
            signs[1-value] += 1
    for p in PERIODS:
        for v in audit["classes"][p]:
            losses[-1] += 2*SCALE*(sum(v)-v[0 if p=="1" else 1])
    return dict(low=losses,tests=len(taps),signs=signs if law!="stratified" else None)


def intervals(rows,old):
    n = sum(r["tests"] for r in rows)
    check(old["groups"]["total"]==n,"number of forecasts")
    lo = list(map(sum,zip(*(r["low"] for r in rows),strict=True)))
    hi = [v+(n if i!=len(lo)-1 else 0) for i,v in enumerate(lo)]
    check(lo[-1]*Q**2==SCALE*old["loss"]["total"][-1],"calendar")
    j = INDICES.index(PRIMARY_ID)
    charge = [(old["bytes"][i]-old["bytes"][PRIMARY_ID])*(SCALE//100000) for i in INDICES]
    raw = [[v-hi[j],w-lo[j]] for v,w in zip(lo,hi,strict=True)]
    raw[j] = [0,0]
    net = [[a+c,b+c] for (a,b),c in zip(raw,charge,strict=True)]
    base = [INDICES.index(i) for i in BASE_IDS]
    signs = list(map(sum,zip(*(r["signs"] for r in rows),strict=True))) if rows[0]["signs"] else None
    return dict(lower=lo,upper=hi,matched=raw,paid=net,signs=signs,
                paid_min=[min(net[i][k] for i in base) for k in (0,1)],
                display_uncertainty=(8*n*SCALE+Q-1)//Q,
                free_calendar=[v-old["reads"]*(SCALE//10) for v in net[-1]])


def settle(old):
    # Use exact, already settled Q18 results, independently checking every bill.
    n = old["groups"]["total"]
    gross = [2*n*UNIT-FACTOR*old["loss"]["total"][i] for i in INDICES]
    cost = [READ*old["reads"]+BYTE*old["bytes"][i] for i in INDICES]
    net = [r-c for r,c in zip(gross,cost,strict=True)]
    j = INDICES.index(PRIMARY_ID)
    l = INDICES.index(LOCAL)
    paid = [net[j]-v for v in net]
    raw = [gross[j]-v for v in gross]
    check(paid==[old["paid"][i] for i in INDICES],"paid gains")
    check(raw==[old["free_or_matched"][i] for i in INDICES],"matched gains")
    check(net[j]-gross[-1]==old["free_calendar"],"calendar")
    wire = old["bytes"][PRIMARY_ID]-old["bytes"][LOCAL]
    delta = cost[j]-cost[l]
    check(wire>0 and wire*BYTE==delta,"synchronization cost")
    return dict(gross=gross,charge=cost,net=net,paid=paid,matched=raw,
                free_calendar=net[j]-gross[-1],extra_bytes=wire,
                gross_threshold=[cost[j],gross[j]] if gross[j]>0 else None,
                unit_threshold=[delta,raw[l]] if raw[l]>0 else None,
                byte_threshold=[raw[l],wire*UNIT])


def solve(streams,priors,audit,previous):
    out = {}
    for order in ORDERS:
        partial = {}
        for side in PANELS:
            tag = order+"/"+side
            partial[side] = {law:calculate(streams[side],order,priors[side],audit[tag],law)
                             for law in LAWS}
        for tag,members in SCOPES.items():
            name = order+"/"+tag
            old = previous["scenarios"][name]
            models = {law:intervals([partial[k][law] for k in members],old) for law in LAWS}
            out[name] = dict(models=models,observed=settle(old))
    return dict(tags=ROUTES,scenarios=out)
