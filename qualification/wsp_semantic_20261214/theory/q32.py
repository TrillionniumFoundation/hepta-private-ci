"""Exact arithmetic reference for the bounded-instant Q32 contract.

This does not call the Rust runtime. It independently computes the same declared
ties-even arithmetic and bounds the difference from real-valued nested utility.
"""
from fractions import Fraction as F
from pathlib import Path
import json,random
from pwlin import clip,nested,rat
from verify import legal_credit_fixture

SCALE=1<<32


def ties_even(q):
    q=rat(q);n,r=divmod(q.numerator,q.denominator)
    return n+int(2*r>q.denominator or 2*r==q.denominator and n&1)


def evaluate(rewards,gamma=F(15,16),K=F(4)):
    gamma,K=rat(gamma),rat(K)
    assert 0<=gamma<=1 and K*SCALE==(K*SCALE).numerator
    assert rewards and len(rewards)<=512 and all(-K<=rat(x)<=K for x in rewards)
    limit=int(K*SCALE);g=ties_even(gamma*SCALE);v=0
    for r in reversed(rewards):
        instant=ties_even(rat(r)*SCALE)
        assert -limit<=instant<=limit
        v=clip(instant+ties_even(F(g*v,SCALE)),-limit,limit)
    return F(v,SCALE)


def error_bound(length,gamma=F(15,16),K=F(4)):
    gamma,K=rat(gamma),rat(K);g=F(ties_even(gamma*SCALE),SCALE)
    local=F(1,SCALE)+K*abs(gamma-g)
    return local*sum(gamma**j for j in range(length))


def main():
    gamma,K=F(15,16),F(4);rng=random.Random(181215);count=0;worst=F(0)
    for n in [1,2,4,16,512]:
        for i in range(32):
            path=[F(rng.randint(-400000,400000),100000)for _ in range(n)]
            err=abs(evaluate(path)-nested(path,gamma,K))
            assert err<=error_bound(n)
            worst=max(worst,err);count+=1
    halfway=[]
    for v in range(-56,57,16):
        q=F(15*v,16);r=ties_even(q)
        assert abs(r-q)==F(1,2) and r%2==0
        halfway.append(dict(input_raw=v,product=str(q),rounded=r))
    same_sum=[[-4,4,4],[F(209,64),0,0]]
    assert [evaluate(p)for p in same_sum]==[F(-1,4),F(209,64)]
    rows=[]
    from pwlin import FiniteLaw,compile_model
    model=FiniteLaw(legal_credit_fixture());exact=compile_model(model)
    for a in [-2,0,4]:
        q=[]
        for action in (0,1,-1):
            q.append(sum(z['p']*evaluate([a,model.payment(z,action)if action else 0])for z in model.levels[1][0]))
        truth=[f(a)for f in exact.Q[0,1,0]]
        assert max(range(3),key=lambda j:q[j])==max(range(3),key=lambda j:truth[j])
        assert max(abs(x-y)for x,y in zip(q,truth,strict=True))<=error_bound(2)
        rows.append(dict(a=a,q=list(map(str,q)),q_decimal=list(map(float,q)),max_error=float(max(abs(x-y)for x,y in zip(q,truth,strict=True)))))
    out=dict(scope='independent arithmetic reference; no claim that a Rust runtime call was made',scale=SCALE,gamma=str(gamma),
        four_slot_uniform_error=str(error_bound(4)),four_slot_uniform_error_decimal=float(error_bound(4)),
        random_paths=count,max_observed_error=float(worst),ties_even=halfway,legal_aliasing_q32=rows,
        legal_same_sum_utilities=[str(evaluate(p))for p in same_sum])
    Path(__file__).with_suffix('.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))


if __name__=='__main__':main()
