"""A separate observed-only integer reference. No access to application states.
Usage: python3 -I -B av_app_reference.py UPSTREAM [REPORT]
"""
from pathlib import Path
import sys,json,os
from collections import Counter
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_app_cases as env
from av_app_cases import compact,pin


def need(ok,why):
    if not ok:raise ValueError(why)


def live(k,mode,method):
    from av_posterior_gate import PosteriorSelector,g
    from local_edit import rows_for
    parent,steps=env.schedule(k,mode)
    e=g.IntegerCheck()
    if method=='posterior':agent=PosteriorSelector(parent,mode,engine=e)
    if method=='observed_old':agent=g.Selector(parent,'bandit',6179,e)
    arm=1
    traces=[]
    for truth,pair in steps:
        if method=='prior':trial=g.launch(parent,arm)
        else:
            arm=agent.begin()
            trial=agent
        prefix=[]
        while (q:=trial.next_query()) is not None:
            i,j=q
            bit=int((truth[i]==j)^(len(prefix)+1==pair[arm]))
            trial.observe(bit)
            prefix.append([i,j,bit])
        if method=='prior':
            event=g.infer(parent,arm,trial,'bandit')
            gate=()
        else:
            event=agent.finish()
            gate=agent.hia_rows()
        need(event['child']==truth and not event['replayed_queries'],'certified')
        traces.append(dict(arm=arm,cost=len(prefix),observed_flip=event['observed_flip'],
          queries=sha256(bytes(x for row in prefix for x in row)).hexdigest(),
          old=pin(rows_for(parent)),child=pin(rows_for(truth)),
          row_changes=sum(x!=y for x,y in zip(parent,truth)),vote_writes=event.get('writes',0),
          gate=pin(gate)))
        parent=event['child']
        if method=='prior':arm=int(event['local'])
    return traces


def fixed(history):
    n=len(history)
    prior=history[-1] if n else 1
    length=prior
    if n:
        a=n-1
        while a and history[a-1]==prior:a-=1
        b=a
        while b and history[b-1]!=prior:b-=1
        if a and n-a==a-b:length=1-prior
    shortest=prior
    for d in range(1,min(n//2,32)+1):
        if history[d:]==history[:-d]:
            shortest=history[-d]
            break
    return dict(restart=0,transfer=1,prior=prior,majority=int(sum(history)*2>=n),
         run_length=length,lag32=history[-32] if n>=32 else prior,shortest=shortest)


def reference(k,mode):
    from av_posterior_gate import g
    actual={method:live(k,mode,method) for method in ('prior','posterior','observed_old')}
    # All live controllers for this lane have terminated before paired prices are evaluated.
    parent,steps=env.schedule(k,mode)
    history=[]
    counts=Counter()
    observed={}
    for n,(truth,pair) in enumerate(steps):
        charges=[g.simulate(parent,arm,truth,pair[arm]) for arm in range(2)]
        picks=fixed(history)
        for method,items in actual.items():
            row=items[n]
            if method=='prior':need(row['arm']==picks['prior'],'prior replay')
            picks[method]=row['arm']
            need(charges[row['arm']]==row['cost'],'query cost')
        counts.update({name:charges[arm] for name,arm in picks.items()})
        history.append(int(sum(x!=y for x,y in zip(parent,truth))<=2))
        parent=truth
    for name,items in actual.items():
        observed[name]=dict(stable=pin(items),flips=sum(int(r['observed_flip']!=0) for r in items),
            transfer=sum(r['arm'] for r in items),row_changes=sum(r['row_changes'] for r in items),
            vote_writes=sum(r['vote_writes'] for r in items))
    return dict(family=env.FAMILIES[k],mode=mode,costs=dict(counts),
        win=counts['posterior']<min(counts[k] for k in ('prior','majority','restart','transfer')),observed=observed)


def historic(src):
    from av_posterior_gate import g
    import selector_frames as old
    pins=json.loads((ROOT/'av_app_inputs.json').read_bytes())['upstream']
    checked={}
    for mode in env.MODES:
        f='results/av_select_'+mode+'.json'
        data=(src/f).read_bytes()
        need(sha256(data).hexdigest()==pins[f],'legacy receipt')
        report=json.loads(data)
        prior=old.BASE
        totals=Counter()
        before=[]
        for (truth,pair),row in zip(old.series(mode),report['trajectory'],strict=True):
            values=[g.simulate(prior,a,truth,pair[a]) for a in (0,1)]
            arm=row['choice']
            trial=g.launch(prior,arm)
            while (q:=trial.next_query()) is not None:
                i,j=q
                trial.observe((truth[i]==j)^(trial.calls+1==pair[arm]))
            need(trial.mapping()==truth and trial.calls==row['cost']==values[arm] and
                sha256(bytes(x for r in trial.history for x in r)).hexdigest()==row['queries'],'old trajectory')
            totals['archived']+=row['cost']
            for name,a in fixed(before).items():totals[name]+=values[a]
            before.append(int(sum(a!=b for a,b in zip(prior,truth))<=2))
            prior=truth
        need(report['metrics']['queries']==totals['archived'] and
          report['integer_control_costs']=={name:totals[key] for name,key in
            [('restart','restart'),('transfer','transfer'),('prior_local','prior'),('local_majority','majority')]}
          and not report['better_than_all'],'archived outcome')
        checked[mode]=dict(costs=dict(totals),old_counterfactual_queries=report['metrics']['internal_replays'],
                           verified=len(before),old_win=False)
    return checked


def report(src):
    os.environ['AV_PERIOD_DEPS']=str(src)
    need(json.loads((ROOT/'av_app_cases.json').read_bytes())==env.plan(),'frozen schedule')
    aggregate={}
    rows=[reference(k,m) for k,m in env.names()]
    for m in env.MODES:
        totals=Counter()
        for r in rows:
            if r['mode']==m:totals.update(r['costs'])
        best=min(totals[key] for key in ('restart','transfer','prior','majority'))
        aggregate[m]=dict(costs=dict(totals),win=totals['posterior']<best,best_original=best,
                          saving=best-totals['posterior'])
    return dict(experiments=rows,aggregated=aggregate,
        historical_review=historic(src),selector_counterfactuals=0,
        query_criterion=all(a['win'] for a in aggregate.values()))


if __name__=='__main__':
    ref=report(Path(sys.argv[1]).resolve())
    if len(sys.argv)==3:
        other=json.loads(Path(sys.argv[2]).read_bytes())
        need(ref==other['reference'],'receipt disagreement')
    print(json.dumps(ref,indent=1,sort_keys=True))
