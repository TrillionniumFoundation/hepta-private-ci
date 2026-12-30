"""Held-out comparison of a single probability gate and a two-context gate."""
from hashlib import sha256
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import context_cases as c
import chooser_gate as g
import chooser_score as old
from chooser_context import ContextSelector
need=g.need
PIN='ab1196bc5c6979288cef739c5dae7c2cc408fd95fba386057757587f7bd40c0b'


def verify():
    old.verify()
    blob=(ROOT/'context_protocol.json').read_bytes()
    need(sha256(blob).hexdigest()==PIN,'context freeze')
    spec=json.loads(blob)
    need(c.manifest()==spec['suites'] and c.TRIAL_SEEDS==spec['seeds'],'context cases')
    for path,v in spec['files'].items():need(sha256((ROOT/path).read_bytes()).hexdigest()==v,'pin')


def live(name,klass,engine):
    learner=klass(c.ORIGIN,mode=c.SPECS[name][1],seed=c.TRIAL_SEEDS[0],engine=engine)
    trace=[]
    for child,hidden in c.cases(name):
        arm=learner.begin()
        click=0
        while learner.next_query() is not None:
            i,j=learner.next_query()
            click+=1
            learner.observe((child[i]==j)^(hidden[arm]==click))
        row=learner.finish()
        need(learner.parent==child and row['cost']==click,'live')
        trace.append(row)
    return trace,learner.hia_rows()


def offline(name):
    parent=c.ORIGIN
    records=[]
    pairs=[]
    for child,hidden in c.cases(name):
        branches=[]
        for a in range(2):
            p=g.launch(parent,a)
            while p.next_query() is not None:
                i,j=p.next_query()
                p.observe((child[i]==j)^(p.calls+1==hidden[a]))
            branches.append(g.infer(parent,a,p,c.SPECS[name][1]))
        need(branches[0]['child']==branches[1]['child']==child,'certified')
        records.append(branches)
        pairs.append(tuple(q['cost'] for q in branches))
        parent=child
    return records,pairs


def replay(records,seed,bandit):
    ctrl=[g.Gate(seed,bandit,g.IntegerCheck()),g.Gate(seed^0x9EA1,bandit,g.IntegerCheck())]
    context=1
    observations=[]
    for pair in records:
        agent=ctrl[context]
        arm=agent.choose()
        row=agent.update(pair[arm])
        row['context']=context
        observations.append(row)
        context=int(row['local'])
    return observations


def one(name,engine):
    bandit=c.SPECS[name][1]=='bandit'
    start=engine.calls
    t,rows=live(name,ContextSelector,engine)
    single,_=live(name,g.Selector,engine)
    records,pairs=offline(name)
    need(engine.calls-start==4*c.ROUNDS,'calls')
    totals=[[0,0],[0,0]]
    hits=[0,0]
    seen=[0,0]
    gaps=[0,0]
    prev=1
    greedy=count=0
    for pair,cost in zip(records,pairs):
        for a in (0,1):totals[prev][a]+=cost[a]
        pick=int((hits[prev]+1)*67268530>=(seen[prev]+2)*19855957)
        count+=cost[pick]
        if not bandit:
            better=int(gaps[prev]>0)
            greedy+=cost[better]
            gaps[prev]+=pair[better]['estimated_d']
        local=int(pair[pick]['local'])
        seen[prev]+=1
        hits[prev]+=local
        prev=local
    best=sum(min(a,b) for a,b in totals)
    base=old.baselines(records,pairs,bandit)
    base.update(best_static_context=best,count_context=count,leader_context=None if bandit else greedy,
                costs_by_context=totals,frequency=seen,local_by_context=hits)
    seed_scores=[]
    for i,seed in enumerate(c.TRIAL_SEEDS):
        cur=replay(records,seed,bandit)
        control=old.seed_path(records,bandit,seed)
        if i==0:need(cur==t and control==single,'live reproduction')
        realized=sum(row['cost'] for row in cur)
        weighted=sum((a*(s['M']-s['level'])+b*s['level'])/s['M'] for (a,b),s in zip(pairs,cur))
        bound=old.upper(pairs,cur,0,bandit)+cur[0]['M']/8*(.75 if bandit else 1)**2
        if not bandit:need(weighted-best<=bound+1e-9,'context guarantee')
        seed_scores.append(dict(context=realized,single=sum(r['cost'] for r in control),
            bound=bound,weighted=weighted,regret_to_context=realized-best,
            cost_audit=sum(x['replayed_queries'] for x in cur)))
    trace=[(s['context'],s['level'],s['action'],s['cost'],s['delta'],s['new_level']) for s in t]
    return dict(arms=base,primary=seed_scores[0],means={k:sum(r[k] for r in seed_scores)/len(seed_scores)
           for k in seed_scores[0]},seed_pairs=[[r['single'],r['context']] for r in seed_scores],
           better_than_single=sum(r['context']<r['single'] for r in seed_scores),
           final_hia_rows=rows,score_only_cost_pairs=pairs,
           fields=['context','level','action','cost','delta','new_level'],primary_trace=trace,
           hia_calls=engine.calls-start,bandit_expected_only=bandit)


def main():
    verify()
    e=g.h.CarryAssembly()
    report={name:one(name,e) for name in c.SPECS}
    return dict(protocol=PIN,program=sha256(Path(__file__).read_bytes()).hexdigest(),service_actions=0,
                hia_calls=e.calls,backend=e.backend,experiments=report)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
