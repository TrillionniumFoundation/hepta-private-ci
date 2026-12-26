"""Combine the two certificates and the early stop union bound."""
from fractions import Fraction as F
import json
from .simultaneous import (D,ALPHA,RESERVE,Q,FULL,B,union,tails,assess,up,shown,check)
from .coefficients import table

M=15
CUT=50757
PREFIX=8
START=84


def family():
    excluded={}
    for m,k in [(12,39907),(13,43521),(14,47140)]:
        # At or below k, at least one direction is unsafe at the boundary.
        # Above k even the full-signal alternative lacks simultaneous power.
        a=union(m,B,k,Q,False)
        b=union(m,B,k+1,FULL,True)
        check(a[0]>ALPHA and b[0]>F(1,20))
        excluded[m]=dict(k=k,false=shown(a),miss_if_raised=shown(b))
    rows=table(M,list(range(CUT-1,CUT+3)))
    for r in rows:
        coarse=assess(M,r['k'])
        for field in ('false','miss'):
            lo,hi=r[field]
            a,b=coarse[field]
            check(a<=lo<=hi<=b)
    check(rows[0]['false'][0]>D//1000 and rows[3]['miss'][0]>D//20)
    limit=(M-1)*B
    check(3**100<2**159 and 100*(limit+CUT)-159*limit>=6000
          and F(M,2**60)<RESERVE)
    prefix=(M-1)*PREFIX
    lost=M*(1-tails(prefix,FULL,START-1)[0][0])
    stop_null=2*tails(M*PREFIX,F(1,2),up(START*M,M-1)-1)[0][1]
    for record in rows[1:3]:
        false=F(record['false'][1],D)+RESERVE
        power=1-F(record['miss'][1],D)-lost
        check(false<ALPHA and power>F(19,20))
        record.update(false_upper=shown((false,false))[1],
                      power_lower=shown((power,power))[0],full=up(record['k']*M,M-1))
    return dict(denominator=D,excluded=excluded,thresholds=rows,b=B,m=M,
                q=str(Q),p=str(FULL),pilot_read=PREFIX,pilot_keep=START,
                pilot_full=up(START*M,M-1),pilot_miss_upper=shown((lost,lost))[1],
                pilot_null_continue_upper=shown((stop_null,stop_null))[1])


if __name__=='__main__':
    print(json.dumps(family(),sort_keys=True,indent=2))
