"""Retrospective range of disagreement audit counts. Never route from archived labels."""
from fractions import Fraction as Q
from roster_gate import check,certificate,FEE,DECAY

def frontier(n,w,l,f):
    """Assume a complete fixed target roster; all disagreements known, no labels
    initially known. Audits query only disagreement labels. With hindsight, determine
    best/worst audit order bounds for arbitrary stopping rules using this certificate.
    """
    check(0<=w+l<=f<=n and min(w,l)>=0 and n>0,'frontier input')
    def audit(q,best_order=False):
        check(0<=q<=f,'bad q')
        # Most informative: verify wins first, then two-wrong. Least: losses first.
        if best_order:
            x=min(q,w); y=max(0,q-(f-l))
        else:
            x=max(0,q-(f-w)); y=min(q,l)
        return certificate(x,y,0,q-x-y,f-q,n-f)
    if not audit(f)['joint_pass']:return None
    def required(best):
        lo,hi=0,f
        while lo+1<hi:
            mid=(lo+hi)//2
            if audit(mid,best)['joint_pass']:hi=mid
            else:lo=mid
        check(not audit(lo,best)['joint_pass'] and audit(hi,best)['joint_pass'],'failed boundary')
        return hi
    first,last=required(True),required(False)
    def price(row,q):
        check(q>=1 and row['joint_pass'],'not eligible')
        return tuple(Q(n,q)*min(row['root_plan_worst_gap'][i]/DECAY,
                                row['paired_worst']['risk'][i]-FEE) for i in (0,1))
    points=[(q,price(audit(q),q)) for q in range(last,f+1)]
    qmax,iv=max(points,key=lambda z:z[1][0])
    check(all(u==qmax or guard[1]<iv[0] for u,guard in points),'uncertain optimum')
    costs={}
    for c in (Q(0),Q(1,1000),Q(1,100),Q(1,20),Q(9,100),Q(1,10)):
        check(all(v[1]<=c or v[0]>c for q,v in points),'ambiguous comparison')
        good=[q for q,v in points if c<v[0]]
        costs[str(c)]=min(good) if good else None
    return dict(earliest=first,order_uniform=last,comparison_points=len(points),
                minimum_audit_price_cap=points[0][1],
                highest_price_cap=iv,at_audits=qmax,required_by_unit_price=costs)
