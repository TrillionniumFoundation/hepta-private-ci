"""Audit repeated simulated rewards. Rows are tasks; trials are shared across teachers."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
import json
import os
from pathlib import Path
from math import prod

HERE = Path(__file__).resolve().parent
QUAL = Path(os.getenv('HEPTA_QUALIFICATION', HERE.parents[1])).resolve()
PANEL = QUAL/'decentralized-cell-learning-r14-20261213/outcome/panel.json'
SHA = 'ea9b1a0a899c99fe90b2fc356685d443634158889e5d6f8d8882d0a76a721102'
ARMS = 'cfmo'
POOL = range(4)


def avg(row):
    items=list(row)
    return F(sum(items),len(items))


def tie_score(scores,values):
    return avg(values[i] for i in POOL if scores[i]==max(scores))


def paired_moments(differences):
    return (avg(differences),avg(x*y for x,y in combinations(differences,2)),
            F(prod(differences)))


def poly(x2,x4):
    return (2*x2-F(32,27)*x4,F(3,2)*x2-x4/2,
            (3+54*x2-32*x4)/25)


def analyze(task):
    sides=task['results']
    assert set(sides)==set(ARMS) and all(len(v)==4 for v in sides.values())
    assert all(r in (0,1) and type(t) is int and t>=0 for v in sides.values() for r,t in v)
    y=[[r for r,t in sides[a]] for a in ARMS]
    fee=[[F(min(64,t),256) for r,t in sides[a]] for a in ARMS]
    sums=list(map(sum,y))
    o={a:F(n,4) for a,n in zip(ARMS,sums)}
    o.update({'net_'+a: o[a]-avg(cost) for a,cost in zip(ARMS,fee)})
    o['emp_max']=max(o[a] for a in ARMS)
    o['same_trial_max']=avg(map(max,zip(*y)))
    estimates=[]
    charges=[]
    for t in POOL:
        train=[sums[i]-y[i][t] for i in POOL]
        estimates.append(tie_score(train,[y[i][t] for i in POOL]))
        charges.append(tie_score(train,[fee[i][t] for i in POOL]))
    o['pilot']=avg(estimates)
    o['selected_cost']=avg(charges)
    o['trial_cost']=F(3,4)*sum(map(sum,fee))
    o['net_with_12_trials']=o['pilot']-o['selected_cost']-o['trial_cost']
    # Symmetrize all independent re-pairings, keeping each teacher's held label unseen.
    # This stronger assumption is deliberately excluded from the core confidence calculation.
    reshuffle=F(0)
    for held in product((0,1),repeat=4):
        ways=prod(n if h else 4-n for h,n in zip(held,sums))
        if ways:
            reshuffle+=ways*tie_score([n-h for n,h in zip(sums,held)],held)
    o['reshuffled_pilot']=reshuffle/256
    for i,j in combinations(POOL,2):
        pair=ARMS[i]+ARMS[j]
        d=[x-z for x,z in zip(y[i],y[j])]
        m,m2,m4=paired_moments(d)
        o.update({pair+'_'+k:v for k,v in
                  [('d',m),('u2',m2),('u4',m4),('naive2',m*m),('abs',abs(m))]})
    return o


def combine(items):
    items=list(items)
    return {k:avg(row[k] for row in items) for k in items[0]}


def critical(lo,hi,n,budget,den=1_000_000):
    """Invert the two one-sided product inequalities, with outward rounding."""
    low,high=0,3*den//4
    while low<high:
        mid=(low+high+1)//2
        if (1+F(mid,den))**n<=lo*budget:
            low=mid
        else:
            high=mid-1
    first=low
    low,high=0,3*den//4
    while low<high:
        mid=(low+high)//2
        if (1-F(mid,2*den))**n<=hi*budget:
            high=mid
        else:
            low=mid+1
    return [F(first,den),F(low,den)]


def contrast(groups,by_domain):
    profiles=defaultdict(list)
    for (d,_),row in groups.items():
        profiles[d if by_domain else 'all'].append(row)
    # Minimum over all fixed teachers/profiles for the intersection-union test.
    # Uniform mixture over the same profiles for the upper endpoint.
    low,high,fast=F(1),F(1),F(0)
    picks={}
    for domain,rows in profiles.items():
        low*=min(prod(1+r['pilot']-r[a] for r in rows) for a in ARMS)
        high*=avg(prod(1-(r['emp_max']-r[a])/2 for r in rows) for a in ARMS)
        scores={a:sum(r[a] for r in rows) for a in ARMS}
        winner=max(scores,key=scores.get)
        picks[domain]=winner
        fast+=scores[winner]
    baseline=fast/len(groups)
    # Leave one complete evaluation unit out. Unstable ties can hurt this comparator.
    selected=[]
    choices=Counter()
    for (d,g),row in groups.items():
        history=profiles[d if by_domain else 'all']
        picked=max(ARMS,key=lambda a: sum(r[a] for r in history)-row[a])
        selected.append(row[picked])
        choices[picked]+=1
    return dict(retrospective_winners=picks,fixed=baseline,
                held_unit_route=avg(selected),choices=dict(choices),
                pilot_gain=avg(r['pilot'] for r in groups.values())-baseline,
                same_batch_gain=avg(r['emp_max'] for r in groups.values())-baseline,
                product_at_zero=low,
                nominal=critical(low,high,len(groups),F(1,40)),
                across_nine=critical(low,high,len(groups),F(1,360)))


def cohort(cases,account):
    by_group=defaultdict(list)
    for key,d,g,data in cases:
        assert not account or g
        by_group[d,g if account else key].append(data)
    groups={k:combine(v) for k,v in by_group.items()}
    meanrow=combine(groups.values())
    pair_names={ARMS[i]+ARMS[j] for i,j in combinations(POOL,2)}
    summary={k:v for k,v in meanrow.items() if k.split('_')[0] not in pair_names}
    summary['net_fixed']=max(meanrow['net_'+a] for a in ARMS)
    future=summary['pilot']-summary['selected_cost']-summary['net_fixed']
    summary['gross_net_increment_after_pilots']=future
    summary['strict_break_even_future_uses']=1+summary['trial_cost']//future if future>0 else None
    profiles={'constant':contrast(groups,False)}
    if len(set(d for d,k in groups))>1:
        profiles['domain']=contrast(groups,True)
    pairs={}
    for i,j in combinations(POOL,2):
        a=ARMS[i]+ARMS[j]
        d,b,c,n,r=[meanrow[a+'_'+s] for s in ('d','u2','u4','naive2','abs')]
        l1,l2,u=poly(b,c)
        row=dict(d=d,observed_absolute=r,squared_sample_mean=n,u2=b,u4=c,
                 lower_abs3_4=l1,lower_abs1=l2,upper_abs1_4=u,
                 simple_positive=(d+b)/2,symmetric_excess=(l1-abs(d))/2,
                 directional_polynomial=[(d+l1)/2,(d+u)/2],
                 reverse_polynomial=[(l1-d)/2,(u-d)/2])
        # These are plug-ins, not guaranteed confidence limits for the population.
        if 0<b<1 and b*b<=c<=b:
            from math import sqrt
            v=sqrt((b-c)/(1-b))
            row['moment_fit']=[sqrt(b**3/c),(b+v)/(1+v)]
        else:
            row['moment_fit']=None
        pairs[a]=row
    return dict(tasks=len(cases),units=len(groups),summary=summary,comparisons=profiles,pairs=pairs)


def report():
    raw=PANEL.read_bytes()
    assert sha256(raw).hexdigest()==SHA
    archive=json.loads(raw)
    assert archive['criteria_variants']=={'1':278} and len(archive['source_sha256'])==12
    cases=[(k,t['domain'],t['group'],analyze(t)) for k,t in archive['tasks'].items()]
    assert len(cases)==278
    result={}
    for account in (False,True):
        for domain in ('all','airline','retail','telecom'):
            if account and domain=='telecom':
                continue
            sub=[t for t in cases if (not account or t[2]) and (domain=='all' or domain==t[1])]
            name=('account_' if account else 'task_')+domain
            result[name]=cohort(sub,account)
    assert result['account_all']['units']==87 and result['account_all']['tasks']==164
    assert sum(len(row['comparisons']) for row in result.values())==9
    return dict(panel_sha256=SHA,cohorts=result)


def format_result():
    return json.dumps(report(),default=lambda x:round(float(x),9),sort_keys=True,indent=2)+'\n'


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(format_result(),end='')
