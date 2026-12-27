"""Exact lower witnesses for the broad invariant domain, independent of the physical generator."""
from fractions import Fraction as F
import json
from renewal_exact import Q,ZMAX,check

CAP=Q*122//125


def witness(z,m,c,part):
    # Ready remains exactly one. The true first row is measured in Q24 words.
    p,g,r=m+part,part,Q-m-c+part
    b=Q-z
    check(0<part<1 and 0<b<Q and min(p,g,r)>0)
    check(p+g<=Q*F(122,125) and p+g+r<=Q)
    check(int(p)==m and int(g)==0 and int(r)==Q-m-c)
    check((2*m*b+Q)//(2*Q)+int(r)==b)
    kick=p*b/Q+g+r-b
    limit=kick/(1-p/Q)
    check(0<kick and limit<F(875,6) and b+limit<Q)
    def error(t):
        return limit*(1-(p/Q)**t)
    check(error(2048)>limit-F(1,10**17))
    return dict(z=z,m=m,c=c,part=str(part),kick=str(kick),limit=str(limit),
                near=float(error(2048)),step64=float(error(64)),
                above=error(64)>ZMAX,fraction=float(limit*6/875))


def family():
    # Constructive grid only. No assertion that this family contains the exact maximum.
    top=F(-1)
    part=1-F(1,Q)
    count=0
    for z in range(126,Q//100+1):
        c=3*z//125
        m=Q-((2*c+1)*Q-1)//(2*z)
        d=(Q-m)*z-Q*c
        if c<3 or m>CAP-2 or not 0<=2*d<Q:
            continue
        count+=1
        limit=(part*(3*Q-z)+d)/(Q-m-part)
        if limit>top:
            top=limit
            record=z,m,c
    best=witness(*record,part)
    check(str(top)==best["limit"] and top>F(9998,10000)*F(875,6))
    return dict(examined=count,example=witness(937,CAP-2,22,F(255,256)),best=best)


if __name__=="__main__":
    print(json.dumps(family(),sort_keys=True,separators=(",",":")))
