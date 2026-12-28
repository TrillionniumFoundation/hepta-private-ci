"""Exact admission power for mandatory, predeclared cohorts."""
from math import comb
from fractions import Fraction as F
from functools import cache
import json


@cache
def lower_tail(m,s,K,k):
    return F(sum(comb(K,j)*comb(m-K,s-j) for j in range(k+1)),comb(m,s))


def plan(m,denom,t):
    # 6 fixed roles; successful use +7, wrong -9, inspection -2; all ticks.
    # Each must pass and the entire unaudited remainder is released or none.
    for s in range(t+1,m):
        g=7*(m-s)-2*s
        if g<=0:
            break
        L=(g+15)//16
        if denom*lower_tail(m,s,L,t)<=1:
            return s,L
    return None


def analyze(m,denom,t):
    design=plan(m,denom,t)
    if design is None:
        return None
    s,L=design
    a=lower_tail(m,s,L,t)
    assert a*denom<=1
    maximum=F(0)
    for K in range(m+1):
        if K>=L:
            maximum=max(maximum,lower_tail(m,s,K,t))
        else:
            assert 7*(m-s)-2*s-16*K>0
    assert maximum==a
    rows=[]
    for K in sorted(set([0,1,m//16,m//8,m//4,L-1,L,min(m,L+t),m])):
        p=lower_tail(m,s,K,t)
        expected_good=sum(F(comb(K,k)*comb(m-K,s-k),comb(m,s))*(7*(m-s)-16*(K-k))
                          for k in range(t+1))
        # If rejected, all 6*s inspections still charged. This arithmetic
        # comparison alone assumes independent draws between roles.
        joint_gain=6*(p**5 * expected_good-2*s)
        marginal_gain=6*(expected_good-2*s)
        rows.append([K,float(p),float(p**6),float(joint_gain),float(marginal_gain)])
    return {'s':s,'L':L,'bound':[a.numerator,a.denominator],'examples':rows,
            'all_good_net':6*(7*(m-s)-2*s),'no_release_cost':12*s,
            'optional_any_bad_if_all_K_eq_L_and_t_zero':float(1-(1-a)**6) if t==0 else None}

def main():
    out={'schema':'hepta.fixed-all-roles.v1','experiments':[],
         'example_columns':['total_bad_per_role','p_single','p_six','joint_net_ticks','optional_net_ticks'],
         'user_or_model_calls':0}
    for t in [0,1,2]:
        for denominator in [20,120]:
            first=None
            checked=0
            sizes=[]
            for m in range(1,257):
                stats=analyze(m,denominator,t)
                if stats:
                    checked+=m+1
                    if first is None:
                        first=m
                    sizes.append([m,stats['s'],stats['L'],stats['bound']])
            out['experiments'].append({'t':t,'denominator':denominator,'first_feasible':first,
                'adversarial_population_checks':checked,'feasible':sizes,
                'grid':{m:analyze(m,denominator,t) for m in sorted(set([first,8,16,24,32,48,64,128,256]))}})
    print(json.dumps(out,separators=(',',':')))


if __name__=='__main__':
    main()
