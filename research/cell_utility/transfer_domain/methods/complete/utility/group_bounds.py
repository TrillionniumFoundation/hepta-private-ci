"""Deterministic sensitivity of fixed dialogue summaries. No scores or identities retained."""
from fractions import Fraction as F

from .aggregate import require


DROPS = (0,1,5,10,25,50,100)


def validate(rows):
    require(type(rows) is tuple and 0<len(rows)<=10000,"invalid group count")
    for row in rows:
        require(type(row) is tuple and len(row)==4 and all(type(v) is int and v>=0 for v in row),
                "invalid count")
        p,c,m,a = row
        require(m<=c<=p and m<=a,"impossible group")


def coarse(n,c,w):
    require(all(type(v) is int and v>=0 for v in (n,c,w)) and n>0 and c+w<=n,
            "requires enough groups for separate events")
    return dict(positive=[int(c>4*w),c],negative=[int(c<4*w),w],
                zero=[n-c-w,n-int(c!=4*w)])


def net(rows):
    validate(rows)
    return tuple(5*c-4*p for p,c,_,_ in rows)


def sensitivity(values,drops=DROPS):
    require(values and all(type(z) is int for z in values)
            and all(type(k) is int and 0<=k<len(values) for k in drops),"invalid deletion budget")
    total = sum(values)
    order = sorted(values)
    ends = {str(k):[total-sum(order[len(order)-k:]),total-sum(order[:k])] for k in drops}
    left = total
    first = 0 if total<=0 else None
    for k,z in enumerate(reversed(order),1):
        if k<len(order) and first is None:
            left -= z
            if left<=0:
                first = k
    return dict(total=total,positive=sum(v>0 for v in values),negative=sum(v<0 for v in values),
                zero=values.count(0),after_deletion=ends,first_nonpositive=first)


def ratios(pairs,k):
    """Exact optimization over all n-k retained groups with a positive denominator."""
    require(pairs and type(k) is int and 0<=k<len(pairs) and
            all(type(a) is type(b) is int and 0<=a<=b for a,b in pairs),"invalid ratio population")
    keep = len(pairs)-k
    denominator = sum(b for a,b in pairs)
    possible_zero = sum(b>0 for _,b in pairs)<=k
    if denominator==0:
        return dict(zero_denominator_possible=True,defined=None)
    def endpoint(sign):
        q = F(sum(a for a,b in pairs),denominator)
        while True:
            items = sorted(pairs,key=lambda z:(sign*(z[0]*q.denominator-z[1]*q.numerator),z[1]),
                           reverse=True)
            chosen = items[:keep]
            if not any(b for _,b in chosen):
                chosen[-1] = next(z for z in items if z[1]>0)
            r = F(sum(a for a,b in chosen),sum(b for a,b in chosen))
            if r == q:
                return str(q)
            require(sign*(r-q)>0,"failed strict fractional improvement")
            q = r
    return dict(zero_denominator_possible=possible_zero,defined=[endpoint(-1),endpoint(1)])


def minimum_for_point(rows):
    """Return a witness count only if a subset attains the necessary recall bound."""
    validate(rows)
    p,c,m,a = map(sum,zip(*rows))
    if p==0 or a==0 or m==0:
        return dict(necessary=None,exact=None,impossible=True)
    keys = lambda z:(10*z[2]-z[3],5*z[1]-4*z[0],z[3],z[0])
    for k,(proposals,correct,matched,total) in enumerate(sorted(rows,key=keys)):
        if 10*m>=a:
            possible = p>0 and a>0 and 5*c>=4*p
            return dict(necessary=k,exact=k if possible else None,impossible=False)
        p -= proposals
        c -= correct
        m -= matched
        a -= total
    return dict(necessary=None,exact=None,impossible=True)


def summarize(rows):
    validate(rows)
    p,c,m,a = map(sum,zip(*rows))
    proxy = sensitivity(net(rows))
    counts = coarse(len(rows),c,p-c)
    require(all(l<=proxy[k]<=h for k,(l,h) in counts.items()),"outside coarse bounds")
    precision = [(b,x) for x,b,_,_ in rows]
    recall = [(v,y) for _,_,v,y in rows]
    return dict(dialogues=len(rows),active_dialogues=sum(x>0 for x,_,_,_ in rows),
                offers=p,correct=c,matched_nonempty=m,actual_nonempty=a,proxy=proxy,
                coarse_sign_limits=counts,
                max_cost_per_offer=str(F(proxy["total"],p)) if p else None,
                max_cost_per_dialogue=str(F(proxy["total"],len(rows))),
                precision={str(k):ratios(precision,k) for k in DROPS},
                recall={str(k):ratios(recall,k) for k in DROPS},
                sensitivity_to_joint_point=minimum_for_point(rows))
