"""Exact two-sender placement of mandatory variable-sized pieces. No transport."""
from bisect import bisect_left,bisect_right
NS=10**9

def plan(sizes,masks,senders,pools,membership,fee=37,original=None):
    """Return an earliest integer deadline and a minimum-edit schedule among ties.

    Sizes exclude the per-piece reply fee. Sender mask 1/2/3 allows sender 0/1/both.
    Each sender belongs to one pool; both sender and pool account for reply bytes.
    Resource specs are integer (bytes/s, startup_ns). No charge for an idle resource.
    Input sequences are finite. Return None if any piece is unavailable.
    """
    count=len(sizes)
    if not (count==len(masks) and all(type(b) is int and b>0 for b in sizes)
            and all(type(m) is int and 0<=m<=3 for m in masks)
            and type(fee) is int and fee>=0 and len(senders)==len(membership)==2
            and 1<=len(pools)<=2 and all(type(i) is int and 0<=i<len(pools) for i in membership)
            and all(type(r) is int and r>0 and type(d) is int and d>=0 for r,d in [*senders,*pools])):
        raise ValueError('integer two-sender model')
    if 0 in masks:
        return None
    if original is None:
        original=[int(m==2) for m in masks]
    if len(original)!=count or any(j not in (0,1) for j in original):
        raise ValueError('reference')
    forced=[0,0]
    # For each reachable optional load on sender 1, retain multiplicity,
    # least Hamming distance to the reference, and lexicographically first bits.
    states={0:(1,0,0)}
    flexible=0
    for i,(m,size) in enumerate(zip(masks,sizes)):
        cost=size+fee
        if m!=3:
            forced[m-1]+=cost
            choices=(m-1,)
        else:
            flexible+=cost
            choices=(0,1)
        nxt={}
        for load,(ways,edits,bits) in states.items():
            for j in choices:
                value=load+(cost if m==3 and j else 0)
                best=(edits+(j!=original[i]),(bits<<1)|j)
                previous,a,b=nxt.get(value,(0,*best))
                nxt[value]=(ways+previous,*min((a,b),best))
        states=nxt
    reach=sorted(states)
    total=sum(forced)+flexible
    def capacity(spec,t):
        rate,delay=spec
        return max(0,(t-delay)*rate//NS)
    def window(t):
        a,b=(capacity(spec,t) for spec in senders)
        x,y=(capacity(pools[p],t) for p in membership)
        common=membership[0]==membership[1]
        if not common:
            a,b=min(a,x),min(b,y)
        lower=max(0,forced[0]+flexible-a)
        upper=min(flexible,b-forced[1])
        l=bisect_left(reach,lower)
        r=bisect_right(reach,upper)
        pool_ok=not common or total<=x
        return dict(interval_B=[lower,upper],shared_pool_ok=pool_ok,capacity_B=[a,b],
                    shared_capacity_B=x if common else None,first_ge_lower_B=reach[l] if l<len(reach) else None,
                    attainable_loads=max(0,r-l),feasible=(pool_ok and l<r))
    deadline=max((delay+(NS*total+rate-1)//rate for rate,delay in [*senders,*pools]),default=0) if total else 0
    low=-1
    while low+1<deadline:
        t=(low+deadline)//2
        if window(t)['feasible']: deadline=t
        else: low=t
    proof=window(deadline)
    a,b=proof['interval_B']
    chosen=reach[bisect_left(reach,a):bisect_right(reach,b)]
    if not proof['feasible'] or not chosen:
        raise ValueError('no placement at deadline')
    edits,encoded,load=min((*states[s][1:],s) for s in chosen)
    order=[(encoded>>(count-1-i))&1 for i in range(count)]
    return dict(deadline_ns=deadline,route=order,sender_B=[forced[0]+flexible-load,forced[1]+load],
                forced_B=forced,flexible_B=flexible,selected_sum_B=load,changes=edits,
                distinct_sums=len(reach),feasible_assignments=sum(n for n,_,_ in states.values()),
                optimal_assignments=sum(states[s][0] for s in chosen),at_deadline=proof,
                prior=window(deadline-1) if deadline else None)
