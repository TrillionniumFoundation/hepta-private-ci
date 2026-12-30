"""Stand-alone reconstruction of two trial observations from the recorded measurements."""
import csv
from fractions import Fraction as F
from hashlib import sha256
from importlib.util import spec_from_file_location,module_from_spec
import json
from math import prod
import os
from pathlib import Path
import random
import subprocess
import sys

HERE=Path(__file__).resolve().parent
R15=Path(os.getenv('HEPTA_R15',HERE.parent)).resolve()
ADOPT=R15/'adoption'
SEED='e729c1510720222bd27b45b0e5f507f6b0854bd5'
FILES={
'design.md':'86fd24b47e08ae9d6cfcc2b0a4a633441d2616a277ea0b0366cea70b6d3eb761',
'experiment.py':'6d29b89c107d7fd585de3ea723608fc3bc57965b14cf6cbc3040ac69af492242',
'paired_tasks.csv':'e4426d44a991b8ba2f4fbf2ca35477e6cecb4b4ba6fc8f470144fa68da6f4502',
'results.json':'e7182b7f40d04b11d3cbfc129137ae44bec5206a313c6333b0d6994b43edac37'}
ALPHA=F(1,120)
BETS=tuple(F(1,2**j) for j in range(1,8))


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':')).encode()


def key(*xs):
    return sha256(canonical(['hepta.r15.usefulness.family.v1',*xs])).hexdigest()


def ratio(v):
    return [format(v.numerator,'x'),format(v.denominator,'x')]


def check_git(repo):
    prefix='qualification/decentralized-cell-learning-r15-20261213/adoption/'
    def git(*args):
        return subprocess.check_output(['git','-C',str(repo),*args])
    names=git('ls-tree','-r','--name-only',SEED,'--',prefix).decode().splitlines()
    assert names==[prefix+k for k in ('design.md','experiment.py')]
    assert not git('ls-tree','-r',SEED+'~1','--',prefix)
    for name in ('design.md','experiment.py'):
        assert sha256(git('show',SEED+':'+prefix+name)).hexdigest()==FILES[name]


def fixture(i,start):
    rng=random.Random(f'r15-adopt/{SEED}/{i}/{start}')
    n=rng.randrange(start,9 if start==5 else 23)
    names=[f'o{j:02}' for j in range(n)]
    source,goal=names[:],names[:]
    rng.shuffle(source)
    rng.shuffle(goal)
    piles=[[source[0]]]
    for x in source[1:]:
        if rng.randrange(4)==0:
            piles.append([])
        piles[-1].append(x)
    before=[('handempty',)]
    stable=repeat=0
    for pile in piles:
        before.extend([('ontable',pile[0]),('clear',pile[-1])])
        before.extend(('on',b,a) for a,b in zip(pile,pile[1:]))
        # Count stable support prefixes and objects necessarily put down twice.
        for j,x in enumerate(pile):
            if goal[:j+1]==pile[:j+1]:
                stable+=1
            elif any(goal.index(y)<goal.index(x) for y in pile[:j]):
                repeat+=1
    after=[('on',b,a) for a,b in zip(goal,goal[1:])]
    return key(sorted(before),sorted(after)), n,len(piles),2*(n-stable+repeat)


def read():
    for path,expected in FILES.items():
        assert sha256((ADOPT/path).read_bytes()).hexdigest()==expected
    truth=json.loads((ADOPT/'results.json').read_bytes())
    assert truth['seed']==SEED
    rows=[]
    seen=set()
    with (ADOPT/'paired_tasks.csv').open() as log:
        for j,v in enumerate(csv.DictReader(log)):
            i,lo,n,e,p,c,s,t=[int(v[k]) for k in ('i lower n expanded parent_loss '
                'candidate_loss parent_calls candidate_calls').split()]
            assert i==j//2 and lo==[5,14][j%2]
            name,size,stacks,optimal=fixture(i,lo)
            assert name==v['task_sha256'] and name not in seen and size==n
            seen.add(name)
            assert c==0 and t==optimal<=4*n-4 and t<=256
            assert 0<=e<=2048 and 0<=s<=256
            if p:
                assert p==1 and e==2048 and s==0 and v['parent_plan']==key(None)
            else:
                assert t<=s<=e and v['parent_plan']!=key(None)
            pc,cc=F(e+8*s,16384),F(2048+8*t,16384)
            assert max(pc,cc)<=F(1,4)
            rows.append(dict(n=n,stacks=stacks,i=i,lo=lo,expanded=e,loss=p,
                             parent_calls=s,candidate_calls=t,p_cost=pc,c_cost=cc,g=p+pc-cc))
    assert len(rows)==truth['unique']==256
    return rows,truth


def adaptive(n,total):
    if not n:
        return F(0)
    grid=1
    while grid<=n+1:
        grid*=2
    return F(min(grid//2,max(0,(total*grid)//(2*n))),grid)


def capital(values,h=F(0),original=None):
    caps=(F(1),)*8
    total=F(0)
    for n,g in enumerate(values):
        bet=adaptive(n,total)
        score=(g-h)/(F(5,4)+h)
        nextcaps=tuple(a*(1+b*score) for a,b in zip(caps,(*BETS,bet),strict=True))
        if original:
            assert original.advance_mixture_capital(caps,n,total,score)==(
                nextcaps,total+score,sum(nextcaps)/8)
        total+=score
        caps=nextcaps
    return sum(caps)/8,caps,total,adaptive(len(values),total)


def upstream(path):
    script=Path(path)/'scripts/dev_clustered_usefulness.py'
    assert sha256(script.read_bytes()).hexdigest()=='264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c'
    spec=spec_from_file_location('trnm_v2',script)
    module=module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def verify(values,truth,original):
    fingerprint='a71bca57d73791e6238ef59f51daf81bd1417e5f116799d5790df8c9542af774'
    study=key(SEED,FILES['design.md'],FILES['experiment.py'])
    family=key('simulation-family','4bd0b42d89ea02bd38af6f93cf20a0ab0cbda9d9')
    members=[key('matched-strata',study,j) for j in range(128)]
    spec=[key('new-forests',study),key('selection-algorithm',study),key(fingerprint,'generic'),
          key(fingerprint,'forest'),study,members,ratio(F(1,4)),ratio(F(0))]
    schema='trnm-conditional-clustered-net-usefulness-v2'
    profile='equal-mixture-seven-dyadic-and-predictable-mean-v1'
    betting=dict(profile=profile,fixed_bets=list(map(ratio,BETS)),weights=[ratio(F(1,8))]*8,
                 adaptive='past-score-mean/2-clipped-to-[0,1/2]-dyadic-floor-v1',
                 adaptive_denominator='2**bit_length(previous_count+1)',
                 aggregation='weighted-sum-never-maximum')
    terms=dict(schema=schema,rational_encoding='signed-hex-ratio',parent=spec[2],candidate=spec[3],
               sampling=key('order',family,spec),loss_and_cost=study,cost_weight=ratio(F(1)),
               cost_cap=spec[-2],net_margin=spec[-1],minimum_clusters=128,maximum_clusters=128,
               aggregation='equal-member-mean-one-step-per-closed-cluster',betting=betting)
    trial=sha256(canonical(terms)).hexdigest()
    if original:
        assert terms==original.MixtureTerms(spec[2],spec[3],terms['sampling'],study,
              cost_cap=F(1,4),minimum_clusters=128,maximum_clusters=128).wire()
    def audit(row,j,gains):
        n=len(gains)
        w,caps,total,nextbet=capital(gains,original=original)
        alpha=F(1,20*j*(j+1))
        final='open' if n==0 else 'crossed' if w*alpha>=1 else 'exhausted'
        assert row['alpha']==str(alpha) and row['status']==final and row['wealth']==float(w)
        assert row['closed']==n and row['outstanding']==(44 if j==1 else 128)-n
        obs=dict(schema=schema+'/observation',rational_encoding='signed-hex-ratio',
                 trial_sha256=row['trial'],ordinal=j,alpha=ratio(alpha),exact_wealth=ratio(w),
                 closed_clusters=n,first_crossing=n if final=='crossed' else None,conditional_status=final,
                 sampling_authenticity_verified=False,complete_cost_authenticity_verified=False,
                 remote_rollback_resistance=False,sybil_independence_verified=False,
                 evaluation_permission_issued=False,useful_work_authorized=False,
                 adoption_authorized=False,settlement_authorized=False,betting_profile=profile,
                 exact_component_capitals=list(map(ratio,caps)),exact_score_sum=ratio(total),
                 next_predictable_bet=ratio(nextbet))
        assert row['observation_digest']==key(obs)
        return dict(observation_digest=key(obs),exact_wealth=ratio(w),score_sum=str(total),
                    status=final,components=list(map(float,caps)),next_bet=str(nextbet))
    prior=json.loads((R15/'chain/paired.json').read_bytes())['final']
    for t in ('prior','final'):
        stage=truth[t]
        assert stage['family']==prior['family']==family and stage['reserved_members']==172
        assert F(stage['risk_spent'])==F(prior['risk_spent'])+ALPHA==F(1,30)
        assert stage['trials'][0]==prior['trials'][0]
        assert not any(stage[k] for k in ('sampling_verified','physical_cost_verified',
                                          'useful_work_authorized','settlement_authorized'))
        assert stage['trials'][1]['trial']==trial
    assert truth['gain']==float(sum(values)/len(values)) and len(values)==128
    assert sum(x>0 for x in values)==truth['positive']==124
    assert sum(x<0 for x in values)==truth['negative']==4
    for extra,w in truth['wealth_after_extra_margin'].items():
        assert float(capital(values,F(extra),original)[0])==w
    return dict(first=audit(prior['trials'][0],1,[F(0)]*44),
                second_before=audit(truth['prior']['trials'][1],2,[]),
                second_after=audit(truth['final']['trials'][1],2,values),
                family=family,trial=trial,spent='1/30',threshold=120)
