"""An exact lower bound for any predictor restricted to past local / non-local flags."""
from hashlib import sha256
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import chooser_gate as g
import chooser_score as old
import alias_cases as c
PIN='ff0ca3e57dee9bf1f54d462e3bc1ffe4587e179ca84d6898fb6feab44eca8684'
need=g.need


def verify():
    old.verify()
    raw=(ROOT/'alias_protocol.json').read_bytes()
    need(sha256(raw).hexdigest()==PIN,'protocol')
    config=json.loads(raw)
    for path,h in config.pop('code').items():need(sha256((ROOT/path).read_bytes()).hexdigest()==h,'pin')
    need(config==c.manifest(),'paired environments')


def collect(phase,early,engine):
    agent=g.Selector(c.ORIGIN,'early' if early else 'truth',c.TRIAL_SEEDS[0],engine)
    trace=[]
    for child,k in c.cases(phase,early):
        a=agent.begin()
        n=0
        while agent.next_query() is not None:
            i,j=agent.next_query()
            n+=1
            agent.observe((child[i]==j)^(n==k))
        r=agent.finish()
        need(r['child']==child and not r['local'] and r['interval'][0]==r['interval'][1],
             'identified and certified')
        trace.append(r)
    # All learning above is complete. Verify the two hypothetical branch costs independently.
    costs=[]
    parent=c.ORIGIN
    for (truth,k),r in zip(c.cases(phase,early),trace):
        pair=tuple(g.simulate(parent,a,truth,k) for a in range(2))
        need(pair[r['action']]==r['cost'] and pair[0]-pair[1]==r['delta'],'blind audit')
        costs.append(pair)
        parent=truth
    return trace,costs


def compare(phase,early,engine):
    trace,costs=collect(phase,early,engine)
    totals={a:0 for a in ['count','leader','last','last_eight','transfer','fresh','hindsight_each','main_gate']}
    seen=[]
    for r,(f,t) in zip(trace,costs):
        # Previous costs are available exactly in these two public noise models.
        past_actions=dict(leader=int(sum(seen)>0),last=int(bool(seen) and seen[-1]>0),
            last_eight=int(sum(seen[-8:])>0),count=int(67268530>=(len(seen)+2)*19855957))
        for name,a in past_actions.items():totals[name]+=(f,t)[a]
        totals['transfer']+=t
        totals['fresh']+=f
        totals['hindsight_each']+=min(f,t)
        totals['main_gate']+=r['cost']
        seen.append(r['delta'])
    totals['hindsight_five']=old.best(costs,5)
    scores=[]
    for seed in c.TRIAL_SEEDS:
        gate=g.Gate(seed,False,g.IntegerCheck())
        n=0
        for i,(f,t) in enumerate(costs):
            a=gate.choose()
            n+=(f,t)[a]
            rec=gate.update(dict(action=a,cost=(f,t)[a],estimated_d=f-t))
            need(i or rec['level']==32,'initial state')
            if seed==c.TRIAL_SEEDS[0]:need(rec['new_level']==trace[i]['new_level'],'update replay')
        scores.append(n)
    need(scores[0]==totals['main_gate'],'primary')
    return dict(totals=totals,all_costs=costs,seeds=scores,
                offline_verification=sum(row['replayed_queries'] for row in trace),
                actions_by_block=[sum(r['action'] for r in trace[i:i+32]) for i in range(0,len(trace),32)])


def paired(early,engine):
    arms=[compare(phase,early,engine) for phase in (0,1)]
    bound=0
    for (fa,ta),(fb,tb) in zip(*(a['all_costs'] for a in arms)):
        bound+=min(fa+fb,ta+tb)
    methods={name:sum(a['totals'][name] for a in arms) for name in arms[0]['totals']}
    for name in ['count','transfer','fresh']:need(methods[name]>=bound,'bound')
    trials=[a+b for a,b in zip(arms[0]['seeds'],arms[1]['seeds'])]
    return dict(phases=arms,totals=methods,lower_bound_flags_only=bound,
                gate_mean=sum(trials)/len(trials),gate_range=[min(trials),max(trials)],
                below_flag_bound=sum(t<bound for t in trials),primary_difference=methods['main_gate']-bound)


def main():
    verify()
    engine=g.h.CarryAssembly()
    honest=paired(False,engine)
    early=paired(True,engine)
    return dict(protocol=PIN,program=sha256(Path(__file__).read_bytes()).hexdigest(),service_actions=0,
                honest=honest,early=early,backend=engine.backend,hia_calls=engine.calls)


if __name__=='__main__':
    print(json.dumps(main(),indent=1,sort_keys=True))
