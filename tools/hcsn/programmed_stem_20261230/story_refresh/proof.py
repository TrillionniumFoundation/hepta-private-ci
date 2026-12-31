"""Rational enclosure of three Q24 coefficients for every admitted theta increment and the cycle invariant."""
from fractions import Fraction as F
from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from cell import (UNIT,LOW,HIGH,Q,RESIDUAL,READ,MARGIN,ALARM,table,need)
from crossing import I,expminus,hit

def survival(t):
    # On [0,.5], odd 13 and even 14 bound exp(-t) with directed integer rounding at every operation.
    need(t.lo>=0 and t.hi<=F(1,2))
    def part(n):
        v=I(1)
        for j in range(n,0,-1):v=1-t*v/j
        return v
    return I(part(13).lo,part(14).hi)

def certify():
    law=table()
    lam=F(1,2)+hit(0)
    eq=F(1,2)/lam
    need(lam.hi<F(7,10))
    offsets=[F(1)]*3
    for d in range(LOW,HIGH+1):
        dt=I(F(d,UNIT))
        a=survival(dt*lam)
        for j,p in enumerate((1-survival(dt),a,eq*(1-a))):
            z=int(law[d-LOW,j])
            v=p*Q-z
            slack=F(1,2)-max(abs(v.lo),abs(v.hi))
            need(slack>0)
            offsets[j]=min(offsets[j],slack)
    err=F(21,Q)
    upper=expminus(F(7,4))
    lower=expminus(F(27,16))
    alarm=F(ALARM,Q)
    need(upper.hi**2+err<alarm<lower.lo**2-err)
    # Exact read-state bound derived from the source contract and audited affine recurrence.
    one=F(RESIDUAL)+F(1,Q)
    raw=F(61,1000)*expminus(F(14,5))-28*one
    observed=raw-2*F(READ)
    need(observed.lo>F(MARGIN))
    return dict(duration_codes=len(law),coefficient_count=law.size,
         table_sha256=hashlib.sha256(law.tobytes()).hexdigest(),
         rounding_slack_ulp_lower=[I(s).show()[0] for s in offsets],
         lambda_zero=lam.show(),age_interval=['27/8','4'],age_lower_open=True,
         timer_error=str(err),timer_early_min=I(lower.lo**2-err).show()[0],
         timer_late_max=I(upper.hi**2+err).show()[1],
         crossing_steps=[7,14],step_error=str(one),
         post_gap_lower=raw.show()[0],read_gap_lower=observed.show()[0],threshold=str(F(MARGIN)),
         slack_lower=(observed-F(MARGIN)).show()[0])
if __name__=='__main__':
    print(json.dumps(certify(),sort_keys=True,indent=1))
