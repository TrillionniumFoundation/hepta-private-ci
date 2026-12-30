"""Independent combinatorial checks. No trial queries are sent to any service."""
from pathlib import Path
from collections import Counter
import json,sys,math,itertools
from fractions import Fraction as F
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from av_period_gate import D,ALL,PeriodSelector,need,g,pair_rows,multiply
from av_posterior_gate import two_runs,posterior,GRID


def extremal():
    durations=[]
    examples=[]
    for p in range(1,D+1):
        for q in range(p,D+1):
            group=list(range(p+q))
            for i in range(2*D+1):
                u,v=group[i%p],group[p+i%q]
                if u!=v:
                    if i>=2*D-3:
                        x=[int(gid==v) for gid in group]
                        prefix=[x[j%p] for j in range(i)]
                        need(prefix==[x[p+j%q] for j in range(i)] and
                             x[i%p]!=x[p+i%q],'two continuations')
                        examples.append(dict(prefix=''.join(map(str,prefix)),periods=[p,q],
                                          next=[x[i%p],x[p+i%q]]))
                    group=[u if g0==v else g0 for g0 in group]
                else:break
            duration=p+q-math.gcd(p,q)
            need(i==duration,'sharp prefix')
            durations.append(duration)
    need(max(durations)==62 and examples,'delay ambiguity bound')
    return dict(pairs=len(durations),worst_required_observations=max(durations),witness=examples)


def validate_mass():
    patterns=checks=0
    for period in range(2,D+1):
        counts=[Counter() for _ in range(period+1)]
        for run in range(1,period):
            for offset in range(period):
                x=0
                counts[0][0]+=1
                for i in range(period):
                    x=(x<<1)|int((i+offset)%period<run)
                    counts[i+1][x]+=1
                patterns+=1
        for n,tab in enumerate(counts):
            for prefix,k in tab.items():
                need(two_runs(period,n,prefix)==k,'two-run count')
                checks+=1
            # The only nonzero analytic classes have <=2 transitions.
            expect=1 if n==0 else 2*sum(math.comb(n-1,c) for c in range(3))
            if n==period:expect-=2
            need(len(tab)==expect,'no unobserved prefix mass')
    full=0
    for n in range(10):
        total=0
        for x in range(1<<n):
            mask=sum(1<<(d-1) for d in range(1,D+1)
              if d>=n or ((x^(x>>d))&((1<<(n-d))-1))==0)
            a,b=posterior(mask,x&mask,n,x)
            pair=[]
            for y in (0,1):
                x1=(x<<1)|y
                m1=mask&~((x^(ALL if y else 0))&((1<<n)-1))
                pair.append(posterior(m1,x1&m1,n+1,x1)[1])
            need(pair[1]==a and sum(pair)==b,'mass conservation')
            full+=1
            total+=b
        need(total==2*(D-1)*GRID,'normalization')
    return dict(rotated_words=patterns,prefix_histogram_cells=checks,
                bayes_branch_identities=full,grid=GRID,grid_bits=GRID.bit_length())


def verify_hia():
    engine=g.h.CarryAssembly()
    for i in range(0,D,2):
        for mask,word in itertools.product(range(4),repeat=2):
            # Another active lag outside the tested pair keeps the set nonempty.
            m=(mask<<i)|(1<<((i+2)%D))
            need(multiply(engine,pair_rows(m),word<<i)==((mask&word)<<i),'HIA slot')
    return engine.calls


def adversary():
    # An offline stress test on miss accounting. A malicious adaptive sender flips
    # the next class on every override, then returns truthful bits within the round.
    initial=tuple(range(7))
    engine=g.IntegerCheck()
    sel=PeriodSelector(initial,engine=engine)
    mistakes=late_changes=0
    for i in range(140):
        s=sel.begin()
        previous=(sel.past&1) if sel.age else 1
        disagree=s!=previous
        if mistakes==2:late_changes+=int(disagree)
        now=(1-s) if disagree else (i%2)
        p=sel.parent
        t=p if now else p[1:]+p[:1]
        while (q:=sel.next_query()) is not None:sel.observe(t[q[0]]==q[1])
        x=sel.finish()
        mistakes+=x['wrong']
    need(mistakes==2 and not late_changes,'freeze')
    d=sel.snapshot()
    d['state']['past']^=1
    try:PeriodSelector.restore(d,engine)
    except ValueError:pass
    else:raise ValueError('changed checkpoint accepted')
    return dict(rounds=sel.round,misses=mistakes,overrides_after_cap=late_changes,mutated_snapshot_rejected=True)


def probability():
    # Mixture of exponential supermartingales. The two modes share alpha by Bonferroni.
    b=json.loads((ROOT/'av_posterior_score.json').read_bytes())['panels']['mixture']
    out={}
    for m,w in [('truth',21),('bandit',24)]:
        row=b[m]
        a=row['log']['changes']
        total=row['log']['margin_sum_micro']
        # Bound log(1600*(a+1)) by next dyadic exponent times .7, using log(2)<.7.
        k=(1600*(a+1)-1).bit_length()
        upper=(w*w*(a+1)*7*k+9)//10
        penalty=math.isqrt(upper)+1
        out[m]=dict(overrides=a,half_width=w,dyadic_exponent=k,
            predictable_margin_lower_micro=total,conservative_penalty=penalty,
            gain_floor=total//10**6-penalty,
            actual=row['costs']['prior_local']-row['costs']['posterior'])
    return out


if __name__=='__main__':print(json.dumps(dict(periods=extremal(),mass=validate_mass(),proof=probability(),
    hia_interpreter_calls=verify_hia(),counterexample=adversary()),sort_keys=True,indent=1))
