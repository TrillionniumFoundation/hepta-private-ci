"""Audit only after every label in the source has been disclosed."""
from fractions import Fraction as F

from event_data import Q
from lag_control import projection,coefficients,sum_terms,total,SCALE
from replay import same


def check(d,e,truth,v,scale,sequence,results):
    n=len(sequence)
    same(len(truth),n+4,"C length")
    terms=[coefficients(d[i],e[i],truth[i+1],truth[i+4],scale) for i in range(n)]
    # Exact independent endpoints and full-batch coefficients.
    for i,(a,b,c) in enumerate(terms):
        for u,endpoint in [(0,d[i]),(1,e[i])]:
            p,q=endpoint
            raw=((F(p,Q)-truth[i+1])**2+(F(q,Q)-truth[i+4])**2)/(4*scale)
            same(raw,total(a,b,c,u),"quadratic endpoints")
    delta=shift=ideal=leader=actual=rounding=round_abs=0
    maximum=0
    for i,(a,b,c) in enumerate(terms):
        # The latest complete term is i-4. Re-sum from scratch.
        first=max(i-3,0)
        h,g,_=sum_terms(terms[:first])
        w=projection(1+h,v+g)
        same(sequence[i],w,"delayed estimate")
        add,extra,_=sum_terms(terms[first:i+1])
        z=projection(1+h+add,v+g+extra)
        distance=min(F(1),abs(add*w-extra)/(1+h+add))
        if abs(w-z)>distance:
            raise ValueError("delayed projection")
        lipschitz=2*max(abs(b),abs(a-b))
        shift+=lipschitz*distance
        predicted=total(a,b,c,w)
        oracle=total(a,b,c,z)
        leader+=oracle
        ideal+=predicted
        delta+=predicted-oracle
        # Analytic quantization allowance, using no observed rounding sign.
        rounded=results[i]
        for j in range(2):
            exact=(d[i][j]+w*(e[i][j]-d[i][j]))/Q
            error=abs(exact-F(rounded[j],Q))
            allowance=F(abs(e[i][j]-d[i][j]),2*Q*SCALE)+F(1,2*Q)
            if error>allowance:
                raise ValueError("Q error")
            label=truth[i+(1 if j==0 else 4)]
            rounding+=allowance*(2*abs(exact-label)+allowance)/(4*scale)
            actual+=(F(rounded[j],Q)-label)**2/(4*scale)
            maximum=max(maximum,error)
        round_abs+=abs(((F(rounded[0],Q)-truth[i+1])**2+
                        (F(rounded[1],Q)-truth[i+4])**2)/(4*scale)-predicted)
    a,b,c=sum_terms(terms)
    best=projection(a,b)
    comparator=total(a,b,c,best)
    regularized=projection(1+a,v+b)
    optimum=total(a,b,c,regularized)+(regularized-v)**2
    if not (leader<=optimum<=comparator+(best-v)**2 and delta<=shift
            and abs(actual-ideal)<=round_abs<=rounding
            and actual-comparator<=(best-v)**2+shift+rounding):
        raise ValueError("path inequality")
    return dict(constant=float(best),oracle=float(comparator/n),regret=float((actual-comparator)/n),
                tighter=float((optimum+delta+rounding-comparator)/n),
                allowance=float(((best-v)**2+shift+rounding)/n),drift=float(shift/n),
                quantization=float(rounding/n),observed_rounding=float(round_abs/n),
                max_error=float(maximum),mean=str(actual/n))
