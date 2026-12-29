"""Exact finite clock registration. Conditional bounds on readings, never on the population."""
from fractions import Fraction as F
from itertools import combinations

def need(ok,label):
    if not ok:raise ValueError(label)
def check(seq):
    need(len(seq)>=2 and all(len(x)==3 and all(type(t)is int and t>=0 for t in x)and x[0]<=x[2]for x in seq),'clock bracket')
    need(all(x[2]<=y[0] and x[1]<y[1]for x,y in zip(seq,seq[1:])),'separate monotone reads')
def width(x):return x[1]-x[0]
def constant(seq):
    low=max(x[1]-x[2]for x in seq)
    high=min(x[1]-x[0]for x in seq)
    return [low,high]if low<=high else None
def difference(b,a):return [b[0]-a[1],b[1]-a[0]]
def subset(x,y):return y[0]<=x[0]<=x[1]<=y[1]
def monotone_assignment(parent,child,origin):
    if not (parent[0][2]<=origin<=parent[-1][0]-child[-1][2]):return False
    current=-1
    merged=[(w,a,b)for a,w,b in parent]+[(w,a+origin,b+origin)for a,w,b in child]
    for w,a,b in sorted(merged):
        current=max(a,current)
        if current>b:return False
    return True
def register(parent,child):
    check(parent);check(child)
    need(len(set(t[1]for t in parent+child))==len(parent)+len(child),'distinct wall samples')
    life=[parent[0][2],parent[-1][0]-child[-1][2]]
    need(width(life)>=0,'lifetime')
    lo=(life[0],-1,-1);hi=(life[1],-1,-1)
    for i,(a,w,b) in enumerate(parent):
        for j,(c,v,d) in enumerate(child):
            if w<v:lo=max(lo,(a-d,i,j))
            else:hi=min(hi,(b-c,i,j))
    if lo[0]>hi[0]:return None
    for p in [lo[0],hi[0]]:need(monotone_assignment(parent,child,p),'greedy realization')
    for p in [lo[0]-1,hi[0]+1]:need(not monotone_assignment(parent,child,p),'adjacent excluded')
    return dict(lifetime_ns=life,lifetime_width_ns=width(life),ordered_ns=[lo[0],hi[0]],ordered_width_ns=hi[0]-lo[0],
                lower_pair=list(lo[1:]),upper_pair=list(hi[1:]),parent_wall_offset_ns=constant(parent),
                child_wall_offset_ns=constant(child))
def joint(parent_sequences,regs):
    # For the measured traces the Cartesian product of offset intervals lies inside both order bands.
    common=constant([x for batch in parent_sequences for x in batch])
    need(common is not None,'common parent offset')
    for r in regs:
        b=r['child_wall_offset_ns'];need(b is not None,'child offset')
        band=difference(b,common)
        need(subset(band,r['ordered_ns']),'full box feasible on this data')
        r.update(unit_ns=band,unit_width_ns=width(band))
    a,b=regs
    return dict(shared_parent_offset_ns=common,origins_difference_order_ns=difference(b['ordered_ns'],a['ordered_ns']),
              origins_difference_unit_ns=difference(b['child_wall_offset_ns'],a['child_wall_offset_ns']))
def pair(f):return [f.numerator,f.denominator]
def clock_rate(calls):
    # Outer windows. In this data all windows are disjoint and seconds strictly increase.
    # A_i <= t_i <= B_i, s_i <= r*t_i + k < s_i + 1, r >= 0.
    lo=[];hi=[]
    for x,y in combinations(calls,2):
        a,b=x['local_ns'];c,d=y['local_ns'];gap=y['protocol_second']-x['protocol_second']
        need(c>b and gap>0,'disjoint, increasing')
        lo.append((F((gap-1)*10**9,d-a),x['height'],y['height']))
        hi.append((F((gap+1)*10**9,c-b),x['height'],y['height']))
    u=max(lo);v=min(hi)
    return dict(strict_lower=pair(u[0]),strict_upper=pair(v[0]),lower_heights=list(u[1:]),upper_heights=list(v[1:]),
        feasible=u[0]<v[0],pairs=len(lo))
