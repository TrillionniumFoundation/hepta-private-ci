"""Extra identifiability examples. Loss at the proposed contact is held fixed."""
from pathlib import Path
from scipy.optimize import brentq
from scipy.integrate import quad
import math,json,sys
from .check import alpha,a,tau,s,D,r,P,scale,sha
here=Path(__file__).resolve().parent
def analyze():
    c=-.01
    A=a-c
    def R(b):return 1.-s*P(A,b)
    def dR(b):return s*quad(lambda u:alpha*math.exp(-alpha*u-b*(A-u))*(A-u),0.,A)[0]
    def F(b):return R(b)/scale(b)
    def criterion(b):return dR(b)*scale(b)-R(b)*D*alpha
    upper=brentq(criterion,0.,100.)
    beta=6.
    other=brentq(lambda b:F(b)-F(beta),0.,upper)
    assert abs(other-beta)>.01 and abs(F(other)-F(beta))<1.e-12
    # Small positive reset gap violating the uniform concavity condition,
    # but not the positivity criterion for this specific pair.
    from .check import kernel,mu,sigma
    example=.075
    assert (example-mu*tau)**2<sigma**2*tau and kernel(6.,0.,example)>0
    limit=1.-s
    result=dict(script=sha(Path(__file__)),source=sha(here/'check.py'),threshold=c,
        reset_distance=A,F_zero=F(0.),max_beta=upper,F_max=F(upper),first=beta,second=other,
        common_contact_loss=scale(beta),common_cost=R(beta),other_cost=scale(beta)*F(other),
        first_value=1.,other_value=scale(beta)/scale(other),zero_weight_at_gap_075=kernel(6.,0.,example))
    return result
if __name__=='__main__':
    r=analyze()
    print(r)
    out=Path(sys.argv[1]) if len(sys.argv)>1 else here/'IDENTIFY.json'
    with out.open('x') as f:json.dump(r,f,indent=2)

