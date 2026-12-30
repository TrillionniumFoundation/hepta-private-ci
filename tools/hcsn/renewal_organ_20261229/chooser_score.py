"""Evaluate the frozen selection rule. Score-only information never enters the live run."""
from pathlib import Path
from hashlib import sha256
import json,sys,math
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import chooser_cases as cases
import chooser_gate as g
need=g.need
PIN='8566b0828be929aff0685d764a8d26d5a72c95b766539a59768a56aca5a76f7b'


def verify():
    blob=(ROOT/'chooser_protocol.json').read_bytes()
    need(sha256(blob).hexdigest()==PIN,'protocol')
    spec=json.loads(blob)
    for filename,h in spec['source'].items():
        need(sha256((ROOT/filename).read_bytes()).hexdigest()==h,'artifact')
    got=json.loads(json.dumps(cases.manifest()))
    need(got==spec['suites'],'stimulus identity')


def real_run(name,engine):
    # Complete the trajectory before constructing any counterfactual scoring tables.
    selector=g.Selector(cases.ORIGIN,mode=cases.SPECS[name][1],seed=cases.TRIAL_SEEDS[0],engine=engine)
    trace=[]
    for truth,hidden in cases.cases(name):
        chosen=selector.begin()
        k=0
        while selector.next_query() is not None:
            i,j=selector.next_query()
            k+=1
            selector.observe((truth[i]==j)^(k==hidden[chosen]))
        obs=selector.finish()
        need(obs['child']==truth and k==obs['cost'],'recovery')
        trace.append(obs)
    return trace,selector.hia_rows()


def tables(name):
    parent=cases.ORIGIN
    mode=cases.SPECS[name][1]
    sessions=[]
    costs=[]
    naive_wrong=ambiguous=covered=exact=0
    for truth,hidden in cases.cases(name):
        records=[]
        for arm in (0,1):
            test=g.launch(parent,arm)
            while test.next_query() is not None:
                i,j=test.next_query()
                test.observe((truth[i]==j)^(test.calls+1==hidden[arm]))
            o=g.infer(parent,arm,test,mode)
            need(o['child']==truth,'score branch')
            records.append(o)
        values=[r['cost'] for r in records]
        for arm,obs in enumerate(records):
            counter=values[1-arm]
            if mode=='bandit':
                # Diagnostic only. This deliberately incorrect assumption is never used to train.
                naive=g.simulate(parent,1-arm,obs['child'],obs['observed_flip'])
            else:
                naive=obs['plug_in']
                lo,hi=obs['interval']
                need(lo<=counter<=hi,'counterfactual interval')
                need(abs(obs['estimated_d']-(values[0]-values[1]))<=obs['radius'],'gradient radius')
                covered+=1
                exact+=lo==hi
                ambiguous+=lo<hi
            naive_wrong+=naive!=counter
        parent=truth
        sessions.append(records)
        costs.append(values)
    return sessions,costs,dict(arms_scored=2*len(costs),inside_interval=covered,
                     exact_interval=exact,ambiguous=ambiguous,naive_wrong=naive_wrong)


def best(costs,budget):
    # Minimum cost with at most budget changes between policies.
    best=[ [costs[0][arm]]*(budget+1) for arm in (0,1) ]
    for current in costs[1:]:
        new=[]
        for a in (0,1):
            new.append([current[a]+min(best[a][k],best[1-a][k-1] if k else 10**12)
                   for k in range(budget+1)])
        best=new
    return min(best[0][-1],best[1][-1])


def baselines(sessions,costs,bandit):
    local=count=greedy=gap=0
    for t,(records,cost) in enumerate(zip(sessions,costs)):
        # Beta(1,1) smoothed count with fixed break-even from the previous experiment.
        arm=int((local+1)*67268530>=(t+2)*19855957)
        count+=cost[arm]
        local+=int(records[arm]['local'])
        if not bandit:
            # Leader from past observable score estimates, with a fresh-start tie break.
            select=int(gap>0)
            greedy+=cost[select]
            gap+=records[select]['estimated_d']
    fixed=[sum(q[a] for q in costs) for a in (0,1)]
    need(best(costs,0)==min(fixed),'oracle')
    return dict(always_fresh=fixed[0],always_transfer=fixed[1],
       hindsight_fixed=min(fixed),hindsight_five_switches=best(costs,5),
       hindsight_free=sum(min(c) for c in costs),ordinary_count=count,
       past_cost_leader=None if bandit else greedy,local_children=local)


def seed_path(sessions,bandit,seed):
    gate=g.Gate(seed,bandit,g.IntegerCheck())
    path=[]
    for pair in sessions:
        action=gate.choose()
        # A sealed branch is exposed only after the decision.
        path.append(gate.update(pair[action]))
    return path


def upper(costs,path,switches,bandit):
    M=path[0]['M']
    if not bandit:
        return M*(.25+switches)/2+sum(o['delta']**2 for o in path)/(2*M)+sum(o['radius'] for o in path)
    e=1/8
    # An expectation bound for an oblivious schedule, not a per-run guarantee.
    growth=M*(.25+switches)*(1-2*e)**2/2
    moment=0
    for cf,ct in costs:
        moment+=max((ct-20)**2/p+(cf-20)**2/(1-p) for p in (e,1-e))+.25
    return growth+moment/(2*M)+e*sum(abs(a-b) for a,b in costs)


def accounting(path,costs,base,bandit):
    actual=sum(o['cost'] for o in path)
    need(actual==sum(c[o['action']] for c,o in zip(costs,path)),'charged cost')
    weighted=sum((a*(o['M']-o['level'])+b*o['level'])/o['M'] for o,(a,b) in zip(path,costs))
    report=dict(actual=actual,weighted=weighted,updates=sum(o['level']!=o['new_level'] for o in path),
        assigned_transfer=sum(o['action'] for o in path),replayed_queries=sum(o['replayed_queries'] for o in path),
        replayed_runs=sum(o['replayed_runs'] for o in path),last_level=path[-1]['new_level'],
        total_estimation_radius=sum(o.get('radius',0) for o in path),
        regret_fixed=actual-base['hindsight_fixed'],regret_five=actual-base['hindsight_five_switches'],
        regret_free=actual-base['hindsight_free'],weighted_regret_fixed=weighted-base['hindsight_fixed'],
        weighted_regret_five=weighted-base['hindsight_five_switches'],
        bound_fixed=upper(costs,path,0,bandit),bound_five=upper(costs,path,5,bandit))
    if not bandit:
        for key in ['fixed','five']:
            need(report['weighted_regret_'+key]<=report['bound_'+key]+1e-10,'pathwise OGD bound')
    return report


def one(name,engine):
    bandit=cases.SPECS[name][1]=='bandit'
    before=engine.calls
    live,rows=real_run(name,engine)
    central=engine.calls-before
    need(central==2*cases.ROUNDS,'native interpreter call count')
    sessions,costs,quality=tables(name)
    base=baselines(sessions,costs,bandit)
    scores=[]
    for i,seed in enumerate(cases.TRIAL_SEEDS):
        path=seed_path(sessions,bandit,seed)
        if i==0:need(path==live,'integer control trajectory')
        scores.append(accounting(path,costs,base,bandit))
    mean={k:sum(row[k] for row in scores)/len(scores) for k in scores[0]}
    count=len(costs)
    actual=[row['actual'] for row in scores]
    waves=[dict(transfer=sum(r['action'] for r in live[i:i+32]),
                start=live[i]['level'],end=live[i+31]['new_level']) for i in range(0,count,32)]
    deviation95=math.sqrt(.5*math.log(20)*sum((a-b)**2 for a,b in costs))
    # Keep enough information to independently score all of the main trajectory.
    observed=[{k:r[k] for k in ['action','level','new_level','delta','cost','observed_flip',
                       'replayed_queries','local']} for r in live]
    return dict(arms=base,quality=quality,primary=scores[0],means=mean,seed_costs=actual,
        range_32=[min(actual),max(actual)],checks=dict(hia_calls=central,
        integer_seed_control=True,prior_certified=count,decision_count=count,
        bandit_bound_is_expectation=bandit,martingale_one_sided_95=deviation95),
        probabilities=waves,final_hia_rows=rows,trajectory=observed,score_only_cost_pairs=costs)


def main():
    verify()
    engine=g.h.CarryAssembly()
    results={name:one(name,engine) for name in cases.SPECS}
    return dict(freeze=PIN,program_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
         backend=engine.backend,hia_calls=engine.calls,service_actions=0,experiments=results)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
