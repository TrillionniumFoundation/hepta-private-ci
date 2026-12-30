"""Predeclared CPU validation. Every learner finishes before any two-arm scoring table exists."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
from fractions import Fraction as F
import json,sys,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_period_env as env
from av_period_gate import PeriodSelector,g,pack,need,DEPS
PLAN='e3bb004a56d6082579efbf5180c006c1e0f785d1d1e04c87a47c2cafd9155277'
NAMES=env.CONTROLS+env.SUBJECTS
OLD={'truth':'8719c61e011d4731cf1924ec1b1abae154ba21d68cda46afec297bf2c7e7ec1a',
     'bandit':'fbf51ab84a59a890f5463f2d3ae2c7fda94ed2d4fb5edf276398668f47945e54'}


def verify():
    path=ROOT/'av_period_plan.json'
    need(sha256(path.read_bytes()).hexdigest()==PLAN,'plan')
    plan=json.loads(path.read_bytes())
    for k,v in plan['files'].items():need(sha256((ROOT/k).read_bytes()).hexdigest()==v,'pinned protocol')
    need(plan['schedules']==env.schedule_digest(),'schedule digest')


def digest(out):return sha256(pack(out)).hexdigest()


def exercise(agent,initial,world,mode,assembly=False,folder=None):
    engine=g.h.CarryAssembly() if assembly else g.IntegerCheck()
    new=agent!='gate_observed'
    s=PeriodSelector(initial,mode,agent,engine) if new else g.Selector(initial,'bandit',6179,engine)
    out=[]
    log=Counter()
    token=None
    for t,(hidden,clock) in enumerate(world):
        arm=s.begin()
        seen=[]
        while (q:=s.next_query()) is not None:
            i,j=q
            bit=int((hidden[i]==j)^(len(seen)+1==clock[arm]))
            s.observe(bit)
            seen.append([i,j,bit])
            if assembly and len(seen)==4:
                old_q=s.next_query()
                checkpoint=Path(folder)/'state.json'
                if t in (0,32,63):
                    key=s.save(checkpoint)
                    if token is not None:
                        try:PeriodSelector.load(checkpoint,engine,token)
                        except ValueError:log['stale_rejected']+=1
                        else:raise ValueError('stale state accepted')
                    s=PeriodSelector.load(checkpoint,engine,key)
                    log['disk']+=1
                else:
                    obj=s.snapshot()
                    s=PeriodSelector.restore(json.loads(pack(obj)),engine,obj['sha256'])
                need(s.next_query()==old_q and s.plan['action']==arm,'resume failure')
                log['prefix_restored']+=1
                log['local_bit_replays']+=len(seen)
        x=s.finish()
        need(x['cost']==len(seen) and x['action']==arm and x['child']==hidden and
             x['replayed_queries']==x['replayed_runs']==0,'live verification')
        # Only receipts from selected observations. Score comparisons happen later.
        receipt=[arm,len(seen),int(x['local']),sha256(bytes(a for q in seen for a in q)).hexdigest()]
        if new:
            if assembly and t in (0,32,63):
                token=s.save(checkpoint)
                s=PeriodSelector.load(checkpoint,engine,token)
                log['disk']+=1
            off=x['wrong']
            receipt.extend([x['forced'],int(x['override']),off,x['reset'],x['after'],
                         x['writes'],x['row_edits'],x['floor_if_local'],s.snapshot()['sha256']])
        out.append(receipt)
    log['engine_calls']=engine.calls
    need(engine.calls==2*len(world)+log['prefix_restored'],'call accounting')
    return out,dict(log),s.snapshot() if new else None


def recommend(bits):
    n=len(bits)
    prior=bits[-1] if n else 1
    run=prior
    if bits:
        k=n-1
        while k>0 and bits[k-1]==bits[-1]:k-=1
        j=k
        while j>0 and bits[j-1]!=bits[-1]:j-=1
        if k>0 and n-k==k-j:run=1-prior
    short=prior
    for d in range(1,min(n//2,32)+1):
        if bits[d:]==bits[:-d]:
            short=bits[-d]
            break
    return [0,1,prior,int(2*sum(bits)>=n),run,bits[-32] if n>=32 else prior,short]


def replay_pair(initial,world):
    parent=initial
    steps=[]
    for target,flips in world:
        obs=int(sum(a!=b for a,b in zip(parent,target))<=2)
        costs=[g.simulate(parent,k,target,flips[k]) for k in range(2)]
        steps.append((obs,costs))
        parent=target
    return steps


def summary(steps,runs):
    cost=Counter()
    history=[]
    records={name:Counter() for name in runs}
    for t,(local,prices) in enumerate(steps):
        picks=recommend(history)
        for k,a in zip(env.CONTROLS,picks):cost[k]+=prices[a]
        for k,out in runs.items():
            arm,c,y,*_=out[t]
            need(c==prices[arm] and y==local,'price replay or label')
            cost[k]+=c
            v=records[k]
            v['transfer']+=arm
            v['rounds']+=1
            if k!='gate_observed':
                _,_,_,_,forced,change,wrong,reset,after,writes,edits,margin,key=out[t]
                need(change==int(picks[2]!=arm) and wrong==int(change and arm!=local),'prior')
                v['forced']+=int(forced is not None)
                v['resets']+=reset
                v['wrong']+=wrong
                v['edits']+=edits
                v['writes']+=writes
                v['changed_generations']+=int(writes>0)
                if change:
                    v['changes']+=1
                    v['wrong' if wrong else 'correct',y]+=1
                    if k=='point' and not wrong:
                        need(prices[picks[2]]-c>=margin>0,'point floor')
                        v['point_floor']+=margin
                need(v['wrong']<=2,'miss cap')
        history.append(local)
    return [cost[k] for k in NAMES],records


def short_bound(proof,counts,mode):
    # One anytime lower bound per group. All comparisons with thresholds are rational.
    d=proof[mode]
    z=F(*d['z'])
    drift=F(0)
    factor=F(1)
    penalty=0
    for i,branch in enumerate(['far','local']):
        n=counts['correct',i]
        wrong=counts['wrong',i]
        b=d[branch]
        drift+=n*F(*b['guaranteed_mean_gain'])
        penalty+=wrong*b['gain_range'][1]
        factor*=F(*b['mgf_max'])**n
    # P(any t with gain <= k - penalty) <= z^k * factor for fixed counts.
    # Equivalently P(any t crossing the data-dependent boundary) <= 1/20 by Ville.
    lo,hi=-100,100000
    # Avoid repeated huge exponentiation by using a small feasible upper bracket.
    hi=1
    while z**hi*factor<=F(1,20):hi*=2
    while lo+1<hi:
        mid=(lo+hi)//2
        if z**mid*factor<=F(1,20):lo=mid
        else:hi=mid
    need(z**lo*factor<=F(1,20)<z**(lo+1)*factor,'boundary')
    return dict(expected_floor_compensator=[(drift-penalty).numerator,(drift-penalty).denominator],
           simultaneous_95_inclusive_floor=lo+1-penalty,worst_wrong_penalty=penalty)


def panel(family,mode,proof,folder):
    traces=[]
    aggregate={k:Counter() for k in env.SUBJECTS}
    examples={}
    totals=[]
    checks=Counter()
    for seq in range(env.N):
        initial,world=env.case(family,seq,mode)
        runs={}
        for k in env.SUBJECTS:
            out,counters,state=exercise(k,initial,world,mode)
            runs[k]=out
            checks['integer_steps']+=counters['engine_calls']
            if seq==0 and k!='gate_observed':
                shadow,usage,receipt=exercise(k,initial,world,mode,True,folder)
                need(out==shadow and state==receipt,'HIA interpreter')
                checks.update(usage)
                examples[k]=dict(receipts=out,final=state)
        # Active policies are now finished. Hidden prices are only used in the scorer.
        steps=replay_pair(initial,world)
        totals_i,stats=summary(steps,runs)
        if family in env.FAMILIES[:3]:
            for k in ('period','point'):
                need(stats[k]['wrong']==stats[k]['resets']==0,'period class')
            need(totals_i[-1]<=totals_i[2],'point violation')
        totals.append(totals_i)
        for k,v in stats.items():aggregate[k].update(v)
        traces.append(digest(runs))
    arr=[sum(r) for r in zip(*totals)]
    group={}
    for k,v in aggregate.items():
        col=NAMES.index(k)
        margins=[a[2]-a[col] for a in totals]
        result=dict(counts={(f'{z[0]}_{z[1]}' if type(z) is tuple else z):n for z,n in v.items()},
             versus_prior=[sum(x>0 for x in margins),sum(x==0 for x in margins),sum(x<0 for x in margins)],
             gain_range=[min(margins),max(margins)],
             individual_strict_wins=sum(a[col]<min(a[:4]) for a in totals),group_wins=arr[col]<min(arr[:4]))
        if k!='gate_observed':result['bound']=short_bound(proof,v,mode)
        group[k]=result
    return dict(costs=dict(zip(NAMES,arr)),sequences=totals,metrics=group,
                digest=digest(traces),crosscheck=dict(checks),first_seed=examples)


def historic(mode):
    need(sha256((DEPS/'selector_frames.py').read_bytes()).hexdigest()=='bb604c6d4c15a78a47929207dd01adec60769f78805513755a3d19eac6f2973b','old schedules')
    import selector_frames as old
    raw=(DEPS/'results'/('av_select_'+mode+'.json')).read_bytes()
    need(sha256(raw).hexdigest()==OLD[mode],'old data')
    previous=json.loads(raw)
    initial=old.BASE
    world=list(old.series(mode))
    # Evidence only, no old live controller or truth-mode counterfactual inference.
    runs={k:exercise(k,initial,world,mode)[0] for k in ('period','point')}
    steps=replay_pair(initial,world)
    arr,stats=summary(steps,runs)
    historic_total=0
    parent=initial
    for (target,flips),item in zip(world,previous['trajectory'],strict=True):
        arm=item['choice']
        trial=g.launch(parent,arm)
        while (q:=trial.next_query()) is not None:
            i,j=q
            trial.observe((target[i]==j)^(trial.calls+1==flips[arm]))
        need(trial.mapping()==target and trial.calls==item['cost'] and
             sha256(bytes(x for row in trial.history for x in row)).hexdigest()==item['queries'],'historical trace')
        historic_total+=trial.calls
        parent=target
    need(historic_total==previous['metrics']['queries'] and
         dict(zip(env.CONTROLS[:4],arr[:4]))==previous['integer_control_costs'],'old aggregate')
    return dict(old_selector=historic_total,reference=previous['integer_control_costs'],
           retrospective={k:arr[NAMES.index(k)] for k in runs},verified=len(steps))


def main():
    verify()
    proof=json.loads((ROOT/'av_period_proof.json').read_bytes())
    with tempfile.TemporaryDirectory() as folder:
        experiments={f:{m:panel(f,m,proof,folder) for m in env.MODES} for f in env.FAMILIES}
    fresh_pass=all(experiments[f][m]['metrics']['period']['group_wins'] for f in env.FAMILIES[:3] for m in env.MODES)
    return dict(plan=PLAN,panels=experiments,columns=NAMES,strict_all_main=fresh_pass,
       trace_format=['arm','cost','local','selected_query_digest','forced','override','wrong','reset','after_lag_mask',
            'gate_row_writes','mapping_changes','prospective_lower_bound_if_local','state_digest'],
       historic_review={m:historic(m) for m in env.MODES},counterfactual_updates=0,
       live_application=False,external_actions=0)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
