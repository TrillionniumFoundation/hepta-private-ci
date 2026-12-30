"""Run with python3 -I -B roster_replay.py. All checks independent of Python -O."""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction as Q
import json,sys
from itertools import combinations,combinations_with_replacement
from functools import lru_cache
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import roster_gate as g
from roster_pricing import frontier
from roster_mix import study
from roster_gate import check,sqrt_iv

INPUT='809e2ac7ff92a7e0bd7946682249b5c3e9959602f5138d1eeb18bf63badff057'
THEOREM='cbbaf32aaf5fb1a2e430a35cb7f00dcf4f96f81ba0cf1fa801ea0d333890090f'

def cp(rows):
    return json.loads(rows)['results']

def aggregate(key,r):
    n,w,l=r['n'],r['wins'],r['losses']
    a,b=r['correct']
    check(a-w==b-l and min(w,l,a-w,n-a-l)>=0,'incoherent aggregate')
    f=r.get('changed')
    if f is not None:check(w+l<=f<=n-a+w,'changes')
    full=g.certificate(w,l,a-w,n-a-l,0,0)
    info=dict(full=full,live=g.request_gate(None,None,None),cost_observed=False,
              prebound_target_roster=False,new_independent_groups=None,
              possible_changes=[w+l,n-a+w] if f is None else [f,f])
    if f is None:return info
    def after(m):
        # For 0 <= m <= w hidden disagreements, worst possible audit order hides m wins.
        # No other side constraints or agreement-label gold is supplied to this certificate.
        return g.certificate(w-m,l,0,f-w-l,m,n-f)
    check(not after(w)['joint_pass'],'all wins hidden')
    info['equal_output_count']=n-f
    info['unknown_all']=g.certificate(0,0,0,0,f,n-f)
    info['changed_only']=after(0)
    for flag in ('joint_pass','joint_linear_pass','plan_pass'):
        if not after(0)[flag]:
            info[flag+'_audits']=None
            continue
        lo,hi=0,w
        while lo+1<hi:
            mid=(lo+hi)//2
            if after(mid)[flag]:lo=mid
            else:hi=mid
        check(after(lo)[flag] and not after(lo+1)[flag],'audit boundary')
        info[flag+'_audits']=dict(changes=f,required=f-lo,worst_residual=lo,
                                      next_fails=True)
    if info.get('joint_pass_audits'):
        d=info['joint_pass_audits']['worst_residual']
        info['pricing']=frontier(n,w,l,f)
        check(info['pricing']['order_uniform']==f-d,'order cross-check')
        info['boundary_at']=after(d)
        info['one_fewer_audit']=after(d+1)
    return info

def vectors(total,n):
    for marks in combinations(range(total+n-1),n-1):
        cuts=(-1,)+marks+(total+n-1,)
        yield tuple(y-x-1 for x,y in zip(cuts,cuts[1:]))

@lru_cache(None)
def f(a,b,n):
    # Independent plan evaluation by eight successive generations and setup
    x=g.terminal(Q(a,n)); y=g.terminal(Q(b,n))
    t=tuple(u-v for u,v in zip(x,reversed(y)))
    for k in range(8,-1,-1):
        t=tuple((u-g.SETUP[k])*8/9 for u in t)
    return t

@lru_cache(None)
def risk(w,l,n):
    # Independent scaling from normalized terminal Y=(Z-1)/3.
    ey=Q(-3*l-(n-w-l),3*n)
    ey2=Q(9*l+(n-w-l),9*n)
    r=sqrt_iv(1+ey2-ey**2)
    return tuple(1+3*(ey-u+1) for u in reversed(r))

def exhaustive():
    ct=pairs=0
    for n in range(1,9):
        for w,l,both,neither,d,e in vectors(n,6):
            row=g.certificate(w,l,both,neither,d,e)
            av=[];rz=[]
            for wa,lb,twowrong in vectors(d,3):
                for s in range(e+1):
                    av.append(f(w+wa+both+s,l+lb+both+s,n))
                    rz.append(risk(w+wa,l+lb,n))
            # Verify sharp endpoints to within rational enclosure width, including ties.
            for arr,expected,selector in [(av,row['root_plan_worst_gap'],min),
                                         (av,row['root_plan_best_gap'],max),
                                         (rz,row['paired_worst']['risk'],min)]:
                for i in [0,1]:
                    check(abs(selector(x[i] for x in arr)-expected[i])<=Q(3,g.SCALE),'finite sharp bounds')
            pairs+=len(av);ct+=1
    hand=[('a',1,2,1),('b',1,2,2),('c',1,1,1),('d',1,1,2),('e',1,2,None),('f',1,1,None)]
    check(g.roster(hand,g.SETUP,g.ZERO)==g.certificate(1,1,1,1,1,1),'public interface')
    for bad in [[],hand+hand,[(1,1,2,None)],[('a',True,2,None)]]:
        try: g.roster(bad,g.SETUP,g.ZERO)
        except ValueError: continue
        raise RuntimeError('invalid evidence accepted')
    return dict(partial_count_tables=ct,comparisons=pairs,invalid_rosters_denied=4)

def log160():
    # ln160=7ln2+ln(5/4), ln(x)=2 atanh((x-1)/(x+1)).
    def log(x):
        z=(x-1)/(x+1); terms=48
        s=2*sum(z**(2*i+1)/(2*i+1) for i in range(terms))
        return s,s+2*z**(2*terms+1)/((2*terms+1)*(1-z*z))
    return [a*7+b for a,b in zip(log(Q(2)),log(Q(5,4)))]

def sample():
    alpha=g.DECAY**9
    def radius(n,i,version):
        lg=log160()[i]
        if n<2:return Q(10)
        e=sqrt_iv(lg/(2*n))[i]
        if version=='old':v=min(Q(1,4),3*e)
        elif version=='center':v=min(Q(1,4),e+e*e)
        elif version=='pairs':
            em=sqrt_iv(lg/(2*(n//2)))[i]
            v=min(Q(1,4),Q(n-1,2*n)*em+Q(1,4*n))
        else:raise ValueError('version')
        pen=v/2 if version=='old' else sqrt_iv(1+v)[i]-1
        return 2*alpha*(min(e,1)+pen)
    target=Q(1,100)
    out={}
    for v in ('old','center','pairs'):
        result={}
        # Matching bound not monotone when switching parity. Optimize each separately.
        for parity in (0,1):
            lo,hi=0,1000000
            while lo+1<hi:
                k=(lo+hi)//2
                if radius(2*k+parity,1,v)<=target:hi=k
                else:lo=k
            n=2*hi+parity
            check(radius(n,1,v)<=target<radius(n-2,0,v),'sample complexity')
            result[['even','odd'][parity]]=n
        out[v]=result
    return out

def tv_demo():
    def moments(mass):
        n=sum(mass)
        x=[Q(i,4) for i in range(5)]
        mu=sum(z*t for z,t in zip(mass,x))/n
        v=sum(z*(t-mu)**2 for z,t in zip(mass,x))/n
        return mu,v,sqrt_iv(1+v)
    laws=[(p,moments(p)) for p in vectors(6,5)]
    count=0
    ceilings={}
    # beta=1 and beta=4, D=Delta=1. Stationary point bracket gives upper bound
    # by centering interval at lower endpoint and using monotonic variance above 1/2.
    for beta in (1,4):
        for k in range(7):
            t=Q(k,6)
            a,b=[min(t,(1+x)/2) for x in sqrt_iv(Q(5,1+beta*beta))]
            ceil=b+beta*(sqrt_iv(1+a*(1-a))[1]-1)
            ceilings[beta,t]=ceil
    for (p,(m,u,r)),(q,(w,v,s)) in combinations_with_replacement(laws,2):
        t=Q(sum(abs(x-y) for x,y in zip(p,q)),12)
        h=min(t,Q(1,2))
        check(abs(u-v)<=h*(1-h),'sharp variance')
        for beta in (1,4):
            val=max(abs(m-w-beta*(r[i]-s[1-i])) for i in (0,1))
            check(val<=ceilings[beta,t]+Q(2*beta,g.SCALE),'sharp risk')
        count+=1
    return dict(laws=len(laws),law_pairs=count,modulus_TV_1_beta1=ceilings[1,Q(1)],
                modulus_TV_1_beta4_upper=ceilings[4,Q(1)])

def witnesses():
    fee=tuple([0]*8+[Q(6,100)])
    p=g.certificate(8,2,0,90,0,0,fee)
    q=g.certificate(8,2,90,0,0,0,fee)
    check(p['paired_worst']==q['paired_worst'] and p['root_plan_worst_gap'][1]<0<
          q['root_plan_worst_gap'][0],'reversal')
    x=g.gap(51,49,100,g.SETUP,g.ZERO);y=g.gap(51,49,100,g.TERMINAL,g.ZERO)
    check(x[1]<0<y[0],'fee timing')
    check(g.terminal(Q(1,100),4)[1]<g.terminal(0,4)[0],'nonmonotone')
    statuses=[g.request_gate(*args) for args in [(True,g.ZERO,g.SETUP),
              (False,g.ZERO,g.SETUP,True,True),(True,None,g.SETUP,True,True),
              (True,g.ZERO,g.ZERO,True,True),(True,g.ZERO,g.SETUP,True,True)]]
    check(all(v.startswith('DENY_') for v in statuses[:4]) and statuses[-1].startswith('ONLY_'),'policy')
    return dict(unchanged_paired=p['paired_worst'],sameWL_agreements_wrong=p['root_plan_worst_gap'],
                sameWL_agreements_right=q['root_plan_worst_gap'],
                setup_gap=x,terminal_gap=y,high_risk_success_001=g.terminal(Q(1,100),4),
                request_cases=statuses)

def main():
    rows=(HERE/'roster_input.json').read_bytes()
    check(sha256(rows).hexdigest()==INPUT,'input hash')
    agg={key:aggregate(key,r) for key,r in cp(rows).items()}
    check(all(x['live']=='DENY_UNVERIFIED' for x in agg.values()),'live default')
    return dict(aggregate_input_sha256=INPUT,reference_theorem_sha256=THEOREM,
                aggregate=agg,class_mixtures=study(cp(rows)),sample_scale=sample(),exhaustive=exhaustive(),
                metric_grid=tv_demo(),counterexamples=witnesses(),external_authorizations=0)

if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1,default=str))
