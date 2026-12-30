"""Paired follow-up using new environments; neither hidden target is a policy input."""
from hashlib import sha256
from pathlib import Path
from collections import Counter
from math import comb
import sys,json,random
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import track as t,track_fast as fast,track_score as old,fast_cases as env
PIN='e0765f0a68d30b14a002fa037960e319e9fa2b8ac1400412dab8f448436814b6'
need=t.need


def verify():
    old.verify()
    raw=(ROOT/'fast_protocol.json').read_bytes()
    spec=json.loads(raw)
    need(sha256(raw).hexdigest()==PIN and spec['suites']==env.manifest(),'protocol')
    for k,v in spec['files'].items():need(sha256((ROOT/k).read_bytes()).hexdigest()==v,'source')


def episode(kind,engine):
    parent_a=t.rows_for(env.old.A0)
    parent_b=t.rows_for(env.old.B0)
    parent_c=t.rows_for(t.compose(env.old.A0,env.old.B0))
    summary=Counter()
    examples=[]
    for a,b,fa,fb in env.sequence(kind):
        first=t.from_rows(parent_a)
        second=t.from_rows(parent_b)
        proc=[]
        for original,truth,flips in ((first,a,fa),(second,b,fb)):
            answer=old.oracle(truth,flips)
            s=fast.Interleaved(original)
            while s.next_query() is not None:s.observe(answer(*s.next_query()))
            need(s.mapping() is not None and s.calls>=max(flips,default=0),'coverage')
            proc.append(s)
        r1,r2=[s.hia_rows() for s in proc]
        predicted=t.compose(t.from_rows(r1),t.from_rows(r2))
        diff,patch=t.write_rows(parent_c,predicted)
        counts=[0,0,0,0]
        # Scoring starts after all learned and composed outputs are fixed.
        for i in t.ID:
            target=b[a[i]]
            observed=t.route(engine,diff,i)
            need(target==observed,'held-out third endpoint')
            summary['heldout_correct']+=1
        for s,p,truth,errors in zip(proc,(first,second),(a,b),(fa,fb)):
            original=old.run(p,old.oracle(truth,errors))
            vote,cold=old.charged_baselines(p,truth,errors)
            need(s.mapping()==original.mapping()==truth,'source answers')
            counts[0]+=s.calls
            counts[1]+=original.calls
            counts[2]+=vote
            counts[3]+=cold
            summary['fewer_than_original']+=int(s.calls<original.calls)
            summary['more_than_original']+=int(s.calls>original.calls)
            summary['fewer_than_vote']+=int(s.calls<vote)
            summary['more_than_vote']+=int(s.calls>vote)
            summary['source_trials']+=1
        for key,value in zip(('interleaved','two_pass','ordinary','fresh'),counts):
            summary[key]+=value
        summary['generations']+=1
        summary['zero_feedback_third']+=1
        summary['writes_third']+=len(patch)
        if not examples:examples=[dict(costs=counts,queries=[s.history for s in proc],third=predicted)]
        parent_a,parent_b,parent_c=r1,r2,diff
    return dict(summary=summary,first_case=examples[0])


def iid(thresh):
    source=random.Random(1900451)
    noise=random.Random(370999+thresh)
    stats=Counter(total=0,rejected=0,silent=0,exact=0,over=0,calls=0)
    for _ in range(2048):
        child=env.old.change(source,'mixed')
        s=fast.Interleaved(t.ID)
        flips=0
        while s.next_query() is not None:
            i,j=s.next_query()
            bit=noise.randrange(10000)<thresh
            flips+=bit
            s.observe((child[i]==j)^bit)
        key='rejected' if s.mapping() is None else 'exact' if s.mapping()==child else 'silent'
        if flips<=2:need(key=='exact','noise model')
        stats[key]+=1
        stats['calls']+=s.calls
        stats['over']+=int(flips>2)
        stats['total']+=1
    p=thresh/10000
    bound=1-sum(comb(51,i)*p**i*(1-p)**(51-i) for i in range(3))
    return dict(stats=stats,upper_failure_probability=bound)


def main():
    verify()
    engine=t.h.CarryAssembly()
    result={name:episode(name,engine) for name in env.SPECS}
    return dict(protocol=PIN,program=sha256(Path(__file__).read_bytes()).hexdigest(),
             summaries=result,posthoc_iid={k:iid(k) for k in (100,300,600,1200)},
             hia_calls=engine.calls,backend=engine.backend,service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
