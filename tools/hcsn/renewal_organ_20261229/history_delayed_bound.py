"""Exact finite-grid checks for the one-memory delayed-sum experiment."""
from fractions import Fraction as F
import math,json
def need(v):
    if not v:raise ValueError('memory')
def small(Q):
    values=list(range(-Q,Q+1))
    masks={sum(int(a+b>0)<<j for j,b in enumerate(values))for a in values}
    need(len(masks)==2*Q+1)
    return [Q,len(masks),(len(masks)-1).bit_length()]
def midpoint(K):
    width=F(2,K)
    # Integrate |a - midpoint|/4 in each equal cell.
    exact=sum((width/2)**2/4 for _ in range(K))
    need(exact==F(1,4*K))
    return [K,str(1-exact)]
def main():
    Q=2**24
    eps=F(20,17*Q)
    pmis=eps-eps**2/4
    # Distinct first values a<a' have the common legal suffix b=-a.
    states=2*Q+1
    report=dict(separation_checks=[small(k)for k in [1,2,4,8,16,32,128]],Q24_states=states,bits=(states-1).bit_length(),
                optimal_continuous_known_gain=[midpoint(k)for k in [1,2,4,16,256,4096]],
                uniform_independent_q24_error_upper=float(pmis),
                sign_reversal_distinct_gain=dict(a=.50,b=-.49,original_sum=.01,observed_sum=float(F(17,20)*F(1,2)-F(23,20)*F(49,100))))
    print(json.dumps(report,sort_keys=True))
if __name__=='__main__':main()
