"""Cost of learning a binary direction using the same metered rule during collection."""
from fractions import Fraction as F
from math import comb
import json
from .protocol import M,B,PREFIX,FULL_START,FULL_CUT,CUT,Q,check
from ..support import counts,FULL,margin,integrate,TOTAL


def tail(n,p,k):
    a,b=p.numerator,p.denominator
    return F(sum(comb(n,i)*a**i*(b-a)**(n-i) for i in range(k,n+1)),b**n)


def first_stop(p):
    n=M*PREFIX
    return 1-tail(n,p,FULL_START)-tail(n,1-p,FULL_START)


def service(p):
    # Independently solve the renewal equation on 1/800 rewards.
    attempted=completed=fees=fail_loss=good=bad=0
    for c,f,w in counts():
        if margin(c,f,FULL)<=0:
            continue
        attempts=100*w
        attempts_ok=(100-f)*w
        attempted+=attempts
        completed+=attempts_ok
        fees+=c*attempts
        fail_loss+=6*c*f*w
        good+=(800-c)*attempts_ok
        bad-=6*(800+c)*attempts_ok
    def gain(q):
        return (q*good+(1-q)*bad-fail_loss-48*attempted)/(800*completed)
    A=gain(p)
    reverse=gain(1-p)
    delivered=F(completed,TOTAL*100)
    for x,v in ((p,A),(1-p,reverse)):
        j=integrate(FULL,x)
        check(j["completion"]==delivered and j["support"]==delivered*v)
    return dict(correct=A,wrong=reverse,delta=A-reverse,arrivals=1/delivered,
                extra_calls=F(6*attempted,completed),fees=F(fees,800*completed))


def errors(p):
    check(p>F(1,2))
    d=2*p-1
    r=(1-p)/p
    return (F(1,2)+r/(1-r))/d


def compute(p):
    g=service(p)
    no=first_stop(p)
    count=M*(B-(B-PREFIX)*no)
    ideal=g["correct"]*count
    wrong=errors(p)*M if p>F(1,2) else F()
    cost=wrong*g["delta"]
    gain=ideal-cost
    return {k:float(v) for k,v in dict(**g,no=no,effective=count,
                public=count*g["arrivals"],prior_known_total=ideal,
                regret_upper=cost,net_lower=gain,ratio_lower=gain/(count*g["arrivals"])).items()}


def report():
    p=FULL
    # All signs tied within an owner, independent across owners.
    def copied(p,cutoff):
        return tail(M,p,cutoff)+tail(M,1-p,cutoff)
    # In a copied stream the gate counts whole producers. Losing one majority block is worst.
    need=(FULL_CUT+B-1)//B
    retained=(CUT+B-1)//B
    need_all=max(need,retained+1)
    need_any=min(need,retained)
    null=F(1,2)
    check(errors(p)==1/(2*(2*p-1)**2))
    return dict(informative=compute(p),fair=compute(null),
                errors_cap_per_node=float(errors(p)),
                repeated_one_bit=dict(full=need,all=need_all,
                                      false_full=float(copied(null,need)),
                                      false_any=float(copied(null,need_any)),
                                      at_q_any=float(tail(M,Q,need_any)),
                                      false_all=float(copied(null,need_all))))


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
