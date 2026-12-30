"""Track two noisy edges and evaluate a third edge without contacting it.
Each baseline receives its own answers at the same per-edge ordinal flips.
"""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json,sys,random
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import track as t
import track_cases as env
PIN='b9bc5ebc585ce693a91790768e531b262cc7de1b3f6e0cd2dad3470a5a6a36b8'
need=t.need


def verify():
    raw=(ROOT/'track_protocol.json').read_bytes()
    need(sha256(raw).hexdigest()==PIN,'frozen protocol')
    spec=json.loads(raw)
    need(spec['suites']==env.manifest(),'schedule')
    for name,digest in spec['files'].items():
        need(sha256((ROOT/name).read_bytes()).hexdigest()==digest,'file')
    return spec


def oracle(truth,positions):
    def answer(i,j):
        answer.calls+=1
        return int((truth[i]==j)^(answer.calls in positions))
    answer.calls=0
    return answer


def run(parent,answer):
    s=t.Tracker(parent)
    old=s.hia_rows()
    while s.next_query() is not None:
        need(s.hia_rows()==old,'weight leak')
        s.observe(answer(*s.next_query()))
    return s


def ordinary(parent,answer):
    """Verify each logical question by residual-aware repetition.
    For a missing parent, enumerate new assignments in raw numeric order.
    """
    left=2
    def question(i,j):
        nonlocal left
        votes=[0,0]
        while max(votes)<=left:
            votes[answer(i,j)]+=1
        out=int(votes[1]>left)
        left-=votes[1-out]
        return out
    if parent is None:
        remaining=list(t.ID)
        output=[None]*16
    else:
        output=list(parent)
        remaining=[]
        for i,j in enumerate(parent):
            if not question(i,j):
                output[i]=None
                remaining.append(j)
        remaining.sort()
    for i in t.ID:
        if output[i] is not None:continue
        candidates=[j for j in remaining if parent is None or j!=parent[i]]
        value=candidates[-1]
        for j in candidates[:-1]:
            if question(i,j):value=j;break
        output[i]=value
        remaining.remove(value)
    return tuple(output)


def charged_baselines(previous,actual,flips):
    costs=[]
    for p in (previous,None):
        arm=oracle(actual,flips)
        need(ordinary(p,arm)==actual,'ordinary baseline')
        costs.append(arm.calls)
    return tuple(costs)


def episode(kind,engine):
    active=(t.rows_for(env.A0),t.rows_for(env.B0),t.rows_for(t.compose(env.A0,env.B0)))
    counts=Counter()
    audit=[]
    initial_calls=engine.calls
    for z,(a,b,ea,eb,ec) in enumerate(env.sequence(kind)):
        # Only the first two environments are queried in the learned path.
        pa,pb,pc=map(t.from_rows,active)
        states=[run(pa,oracle(a,ea)),run(pb,oracle(b,eb))]
        need(all(s.mapping() is not None for s in states),'reject in local support')
        left,right=(t.from_rows(s.hia_rows()) for s in states)
        inferred=t.compose(left,right)
        compiled,edits=t.write_rows(active[2],inferred)
        counts['third_queries']+=0
        next_state=(states[0].hia_rows(),states[1].hia_rows(),compiled)
        # Only now form the held-out answer for scoring and separate reference arms.
        ref=tuple(b[a[i]] for i in t.ID)
        need((left,right,inferred)==(a,b,ref),'recovery')
        for i in t.ID:
            icon=t.route(engine,next_state[0],i)
            task=t.route(engine,next_state[1],icon)
            direct=t.route(engine,next_state[2],i)
            need(icon==a[i] and task==direct==ref[i],'held-out composed map')
            counts['third_exact']+=1
        counts['third_whole']+=1
        counts['third_unchanged']+=int(pc==ref)
        counts['third_outside_two_swaps']+=int(t.distance(tuple(pc.index(j) for j in ref))>2)
        changed=sum(x!=y for x,y in zip(pc,ref))
        need(len(edits)==changed,'minimal third edits')
        counts['third_changes']+=changed
        counts['third_retained']+=16-changed
        counts['written_rows']+=sum(len(s.edits) for s in states)+changed
        counts['source_clicks']+=sum(s.calls for s in states)
        counts['injected_source_flips']+=len(ea)+len(eb)
        tests=[charged_baselines(*args) for args in [(pa,a,ea),(pb,b,eb),(pc,ref,ec)]]
        counts['ordinary_first_two']+=sum(x[0] for x in tests[:2])
        counts['fresh_first_two']+=sum(x[1] for x in tests[:2])
        counts['independent_third']+=tests[2][0]
        counts['ordinary_all_three']+=sum(x[0] for x in tests)
        counts['fresh_all_three']+=sum(x[1] for x in tests)
        counts['generations']+=1
        if z<2:
            audit.append(dict(parent=[pa,pb,pc],queries=[s.history for s in states],
                 first_two=[left,right],composition=inferred,third_writes=edits))
        active=next_state
    counts['hia_calls']=engine.calls-initial_calls
    need(counts['hia_calls']==48*counts['generations'],'HIA budget')
    return dict(counts=counts,first_two_generations=audit,terminal_rows=active)


def noisy(threshold,n):
    source=random.Random(env.NOISE_SEED)
    noise=random.Random(env.NOISE_SEED+threshold)
    stats=Counter(episodes=0,silent=0,rejected=0,exact=0,above_budget=0,guaranteed=0,flips=0,total_cost=0)
    witness=None
    for _ in range(n):
        child=env.change(source,'mixed')
        s=t.Tracker(t.ID)
        bad=[]
        while s.next_query() is not None:
            i,j=s.next_query()
            flip=noise.randrange(10000)<threshold
            if flip:bad.append(s.calls+1)
            s.observe((child[i]==j)^flip)
        label='rejected' if s.mapping() is None else 'exact' if s.mapping()==child else 'silent'
        if len(bad)<=2:need(label=='exact','within guarantee')
        elif label=='silent' and witness is None:
            witness=dict(child=child,positions=bad,calls=s.calls,output=s.mapping())
        if label=='rejected':need(s.hia_rows()==t.rows_for(t.ID),'reject changed parent')
        stats[label]+=1
        stats['guaranteed' if len(bad)<=2 else 'above_budget']+=1
        stats['flips']+=len(bad)
        stats['episodes']+=1
        stats['total_cost']+=s.calls
    return dict(stats=stats,first_silent=witness)


def main():
    spec=verify()
    engine=t.h.CarryAssembly()
    episodes={name:episode(name,engine) for name in env.SPECS}
    iid={str(x):noisy(x,spec['suites']['episodes_per_noise']) for x in spec['suites']['noise_per_10000']}
    return dict(protocol=PIN,program=sha256(Path(__file__).read_bytes()).hexdigest(),
                episodes=episodes,noise_per_10000=iid,service_actions=0,
                backend=engine.backend,hia_calls=engine.calls)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
