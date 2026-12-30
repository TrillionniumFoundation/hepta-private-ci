"""Execute the masked two-task test and keep its counterexample explicit."""
from hashlib import sha256
from collections import Counter
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import track as t,track_fast as fast,track_bridge as shared,bridge_cases as c
from track_limits import run
from track_score import verify as verify_base
PIN='9a2fc5d372f583381505e5c46c50869125915a58c042dff98f497893b528af11'
need=t.need


def verify():
    verify_base()
    raw=(ROOT/'bridge_protocol.json').read_bytes()
    spec=json.loads(raw)
    need(sha256(raw).hexdigest()==PIN and c.manifest()==spec['data'],'freeze')
    for name,digest in spec['files'].items():
        need(sha256((ROOT/name).read_bytes()).hexdigest()==digest,'source')


def reliable_without_relation(before,child):
    """Illustrative unrestricted comparator, when a preceding audit proved both flips spent."""
    cost=0
    remaining=[]
    rows=[]
    for i,j in enumerate(before):
        cost+=1
        if child[i]!=j:
            rows.append(i)
            remaining.append(j)
    output=list(before)
    for i in rows:
        permitted=[j for j in remaining if j!=before[i]]
        pick=permitted[-1]
        for j in permitted[:-1]:
            cost+=1
            if child[i]==j:pick=j;break
        output[i]=pick
        remaining.remove(pick)
    need(tuple(output)==child,'independent unrestricted control')
    return cost


def experiment():
    engine=t.h.CarryAssembly()
    active=(t.rows_for(c.A0),t.rows_for(c.B0))
    stats=Counter()
    examples=[]
    for a,b,bad in c.suite():
        pa,pb=map(t.from_rows,active)
        s=shared.Bridge(pa,pb)
        while s.next_query() is not None:
            task,i,j=s.next_query()
            need((task=='A' and pa[i]<8) or (task=='B' and pb.index(j)>=8),'masked query')
            truth=a if task=='A' else b
            s.observe((truth[i]==j)^(len(s.history)+1 in bad))
            stats['queries_'+task]+=1
        # No truth or future seed is an argument to the learner.
        need(s.mapping()==(a,b) and len(s.history)>=max(bad),'transfer')
        if len(examples)<2:
            examples.append(dict(parent=[pa,pb],history=s.history,edits=s.edits,output=s.mapping()))
        active=s.hia_rows()
        decoded=[tuple(t.route(engine,rows,i) for i in t.ID) for rows in active]
        need(decoded==[a,b],'all outputs')
        for x in t.ID:
            if x>=8:
                i=pa.index(x)
                need(decoded[0][i]==a[i],'unobserved A')
                stats['A_changed_unobserved']+=a[i]!=pa[i]
                stats['A_unobserved_exact']+=1
            else:
                j=pb[x]
                need(decoded[1].index(j)==b.index(j),'unobserved B')
                stats['B_changed_unobserved']+=b.index(j)!=x
                stats['B_unobserved_exact']+=1
        stats['row_writes']+=sum(len(p) for p in s.edits)
        stats['generations']+=1
        stats['actual_pooled_errors']+=len(bad)
        # Unrestricted baselines can ask every row and target. The two planted errors
        # are at global ordinal positions, so after A they no longer affect B.
        independent=run(fast.Interleaved,a,bad,pa)
        need(independent.mapping()==a and independent.calls>=max(bad),'reference A')
        observed_wrong=sum((independent.mapping()[i]==j)!=bit for i,j,bit in independent.history)
        need(observed_wrong==2,'remaining error budget')
        relaxed=reliable_without_relation(pb,b)
        separate=run(fast.Interleaved,b,(),pb)
        need(separate.mapping()==b,'reference B')
        stats['two_independent_trackers']+=independent.calls+separate.calls
        stats['residual_aware_unrestricted']+=independent.calls+relaxed
        stats['shared']+=len(s.history)
    need(stats['shared']==stats['queries_A']+stats['queries_B'],'cost')
    return dict(summary=stats,examples=examples,hia_calls=engine.calls,backend=engine.backend)


def failure():
    # A changes only on the unseen A half. B changes only on the unseen B classes.
    a=list(t.ID)
    b=list(t.ID)
    a[8],a[9]=a[9],a[8]
    b[0],b[1]=b[1],b[0]
    observed=[]
    for left,right in [(t.ID,t.ID),(a,b)]:
        sim=shared.Bridge(t.ID,t.ID)
        while sim.next_query() is not None:
            task,i,j=sim.next_query()
            actual=left if task=='A' else right
            sim.observe(actual[i]==j)
        observed.append(sim.history)
        need(sim.mapping()==(t.ID,t.ID),'apparently stable')
    need(observed[0]==observed[1],'alias')
    return dict(truth_outside_contract=[a,b],same_trace_as_unchanged=observed[0],
                missed_updates=4,appears_stable=True)


def main():
    verify()
    return dict(protocol=PIN,program=sha256(Path(__file__).read_bytes()).hexdigest(),
         test=experiment(),counterexample=failure(),service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
