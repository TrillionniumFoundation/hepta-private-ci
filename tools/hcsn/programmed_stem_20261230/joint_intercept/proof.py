"""Independent scalar certificate for the ideal local bias. Does not claim full-network rounding."""
from pathlib import Path
from fractions import Fraction as F
import json,sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/"joint_transport")]
from interval import step,constants,I,certificate,S
from patch import BIAS,GAIN,need

def check():
    prior=certificate()
    h=F(4,5)
    b,a=step(h,I(F(1,2)),I(F(1,2)),I(F(7,20)))
    lam,hit,eq,s=constants(h)
    need(s.l>b.h and a.l>eq.h)
    low=6*(b-F(3,8))
    high=6*(s+hit*F(3,8)*(a-eq)-F(3,8))
    beta=F(BIAS)
    # The original matched mask of 128 / 129 cancels its reciprocal in the output scale.
    pos=F(prior["mixed_margin_strict"])-beta*high.h
    neg=beta*low.l
    lower=GAIN*min(pos,neg)
    need(lower>F(7,5))
    # Type mismatch by at least one signed bit. This is the bias path alone.
    spill=GAIN*beta*high.h*129*I(4).expneg().h**7
    need(spill<F(1,10**8))
    return dict(ideal=True,actual_full_network_enclosure=False,scale=S,
      first_b=b.digits(),first_a=a.digits(),abs_intercept_amplitude_low=low.digits(),
      abs_intercept_amplitude_high=high.digits(),gain=GAIN,beta=str(beta),
      positive_margin_sufficient=float(GAIN*pos),negative_margin_sufficient=float(GAIN*neg),
      lower_bound=str(lower),ideal_foreign_type_intercept_upper=float(spill))

if __name__=="__main__":print(json.dumps(check(),indent=2,sort_keys=True))
