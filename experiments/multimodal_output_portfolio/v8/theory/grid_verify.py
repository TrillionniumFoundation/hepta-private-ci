"""Independent continuous-time Markov chain approximation of the OU example.

This code does not call the analytic solver. It reads its public intervals once
to measure discretization error. Python 3.11+, standard library only.
"""
from bisect import bisect_left
from functools import cache
import json
from pathlib import Path

if not __debug__:
    raise SystemExit("assertions required")


def initialize(n):
    # y = -x, h = 1/n. Fundamental solutions of Qf=f on the grid.
    a=[1.,1.]
    b=[0.,1./n]
    da,db=0.,1./n
    ratios=[1.]
    for i in range(1,3*n):
        p,q=n*n+i/2,n*n-i/2
        da,db=(a[-1]+p*da)/q,(b[-1]+p*db)/q
        # contact at i and i+1, both exactly one
        ratios.append(db/(a[-1]*db-b[-1]*da))
        a.append(a[-1]+da)
        b.append(b[-1]+db)
    assert all(x<y for x,y in zip(ratios,ratios[1:]))
    assert ratios[-1]>10/3
    return a,b,ratios


def response(n):
    a,b,ratios=initialize(n)

    def value(g,terminal,index,audit=False):
        l=2-g
        u=2-terminal
        k=bisect_left(ratios,u/l)
        if k==0:
            return g
        slope=(l-u*a[k])/b[k]
        def prof(i):
            return a[i]*u+b[i]*slope if i<k else l
        def update(i):
            p,q=n*n+i/2,n*n-i/2
            return max(l,(p*prof(i-1)+q*prof(i+1))/(1+p+q))
        if audit:
            error=max(abs(update(i)-prof(i)) for i in range(1,3*n))
            assert error < 1.e-12
        return 2-prof(index)
    return value


@cache
def emit(s):
    result=2.
    for m in range(1,16,2):
        if m & 14 & ~s:
            continue
        t,a,i,v=[int(bool(m&s&(1<<j))) for j in range(4)]
        result=min(result,1.4-.3*t-.14*a-.145*i-.165*v-.145*a*v-.05*t*i+.09*a*i*(1-v))
    return result


@cache
def kernel(mask):
    outcomes=[]
    for m in range(16):
        if m&~mask:
            continue
        p=1.
        for j,u in enumerate((22,19,21,18)):
            if (1<<j)&mask:
                p *= u/32 if (1<<j)&m else 1-u/32
        outcomes.append((m,p))
    assert sum(p for m,p in outcomes)==1
    return outcomes


def run_grid(n,r):
    value=response(n)
    for j in range(1,32):
        value(1.4,1.4-j/32,j*n//32,True)
    @cache
    def probe(m,s,h,k):
        target=0.
        for mark,prob in kernel(m):
            s2=s|mark
            next_cost=visit(s2,0 if mark else 2,k)
            target+=prob*min(emit(s2),2-r*(2-next_cost))
        index=(4+2*(m.bit_count()-1)+h)*(n//32)
        return value(emit(s),target,index)

    @cache
    def visit(s,h,b):
        choices=[emit(s)]
        if isinstance(b,int):
            for m in range(1,16):
                if m.bit_count()<=b:
                    choices.append(probe(m,s,h,b-m.bit_count()))
        else:
            choices.extend(probe(m,s,h,b[i+1:]) for i,m in enumerate(b))
        return min(choices)

    # Every feasibility-checked finite ordered list, including all prefixes.
    def programs(b):
        yield ()
        for m in range(1,16):
            if m.bit_count()<=b:
                for tail in programs(b-m.bit_count()):
                    yield (m,)+tail
    rows=[]
    for b in (1,2,3,4):
        schedules=list(programs(b))
        assert len(schedules)==(5,27,143,756)[b-1]
        rows.append(dict(budget=b,adaptive=visit(0,0,b),
                         committed=min(visit(0,0,s) for s in schedules)))
    probe.cache_clear()
    visit.cache_clear()
    return rows


def check():
    baseline=json.loads(Path(__file__).with_name('ou_portfolio.json').read_bytes())
    def midpoint(p,k):
        z=p[k]
        return (z['lower']+z['upper'])/(2*baseline['scale'])
    truth={(p['budget'],p['survival_units']/baseline['retention_scale'],k):midpoint(p,k)
           for p in baseline['panels'] for k in ('committed','adaptive')}
    results=[]
    prev=None
    for n in [32,64,128,256,512,1024]:
        errors=[]
        for r in [0.,10/16,13/16,15/16,244/256,31/32,252/256,255/256,1.]:
            for p in run_grid(n,r):
                assert p['adaptive']<=p['committed']+1e-12
                for k in ('adaptive','committed'):
                    errors.append(abs(p[k]-truth[p['budget'],r,k]))
        assert len(errors)==len(truth)==72
        worst=max(errors)
        assert worst*n*n < 1.
        results.append(dict(step_denominator=n,errors=len(errors),max_abs_error=worst,
                            scaled_error=worst*n*n,halving_ratio=prev/worst if prev else None))
        prev=worst
    assert prev<1e-6
    return results


if __name__=='__main__':
    print(json.dumps(check(),indent=2))
