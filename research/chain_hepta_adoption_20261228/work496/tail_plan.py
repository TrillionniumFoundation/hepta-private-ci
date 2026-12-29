"""Earliest integer deadline for replicated full pieces and at most one shorter piece."""
from math import lcm
from pathlib import Path
import runpy

_PATH=Path(__file__).resolve()
_LOCAL=_PATH.with_name('replica_deadline.py')
_FIXED=_LOCAL if _LOCAL.is_file() else _PATH.parent.parent/'work485'/'replica_deadline.py'
equal_plan=runpy.run_path(str(_FIXED))['plan']
NS=10**9

def plan(unit, masks, tail, tail_mask, senders, pools, membership,
         sender_fee=0, reply_fee=0, pool_reply_fee=0):
    """Return (minimum_ns, sender_indices, proof) or None for missing coverage.

    Each full piece and the optional final tail is required exactly once.
    Resources are (bytes_per_second, startup_ns). Fees are integer bytes.
    sender_fee applies once per used sender. reply_fee and pool_reply_fee
    apply separately to each piece in the respective budget. Masks use
    sender index bits. With no tail pass tail=tail_mask=0.
    """
    n,b=len(senders),len(pools)
    def valid(x): return type(x) is int and x>=0
    if not (1<=n<=3 and 1<=b<=3 and len(membership)==n and
            all(valid(j) and j<b for j in membership) and
            all(valid(r) and r and valid(d) for r,d in [*senders,*pools]) and
            all(valid(x) for x in (unit,tail,sender_fee,reply_fee,pool_reply_fee)) and
            0<=tail<unit and all(valid(m) and m<1<<n for m in [*masks,tail_mask]) and
            (tail or not tail_mask)):
        raise ValueError('one-tail integer model')
    if any(m==0 for m in masks) or (tail and not tail_mask):
        return None
    # An integral time grid makes the fixed cost per resource an exact shift.
    scale=lcm(*(r for r,d in [*senders,*pools]))
    width=lcm(unit+reply_fee,unit+pool_reply_fee)
    def adjust(resources,overhead,fee,selected):
        k=width//(unit+overhead)
        return [(rate*k,scale*latency+NS*(scale//rate)*
                 (fee+(tail+overhead if i==selected else 0)))
                for i,(rate,latency) in enumerate(resources)]
    candidates=[]
    stripes=[([m],1) for m in masks]
    choices=[j for j in range(n) if tail_mask>>j&1] if tail else [None]
    for j in choices:
        owner=membership[j] if j is not None else None
        lanes=adjust(senders,reply_fee,sender_fee,j)
        groups=adjust(pools,pool_reply_fee,0,owner)
        ticks,rows,_=equal_plan(width*scale,0,lanes,groups,membership,stripes)
        # Empty equal-size work on a tail-only resource still costs time.
        tail_ticks=max(lanes[j][1],groups[owner][1]) if tail else 0
        t=(max(ticks,tail_ticks)+scale-1)//scale
        route=[row[0][1] for row in rows]+([j] if tail else [])
        candidates.append(dict(tail_sender=j,minimum_ns=t,assignment=route,
                               full_ticks=ticks,tail_floor_ticks=tail_ticks))
    best=min(candidates,key=lambda r:(r['minimum_ns'],r['assignment']))
    return best['minimum_ns'],best['assignment'],dict(ticks_per_ns=scale,
        transformed_piece=width*scale,branches=candidates)
