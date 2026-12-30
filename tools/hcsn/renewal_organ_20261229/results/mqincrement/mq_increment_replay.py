"""Finite optimum certificates for only the pre-existing CF2400 cases."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_increment_kempe import CP,optimize,price
from mq_increment_lower import conflicts
from mq_increment_verify import *
from mq_increment_online import Snapshot
from itertools import combinations
from mq_branch_cf import PIN
from mq_branch_shared import SEAL,PARSE

def upper_all(base,small,F,k):
    # Warm start by temporarily forcing a duplicated local quota.
    # This restriction is NEVER used in the lower bound.
    for g in F.slots:
        if F.slots.count(g)<2 or g.bit_count()!=3:continue
        compatible=[(u,v) for u,v in combinations(b.bits(g),2) if not (F.G[u]>>v)&1]
        if len(compatible)==1:break
    else:raise ValueError('no warm start')
    u,v=compatible[0]
    names=list(range(len(small)));names[u]=v
    merged=b.merge_groups(small,names)
    rows=list(merged.values())
    greedy=b.solve(rows,0)
    b.verify(rows,greedy)
    b.check(greedy['upper']==k,'starting coloring')
    w=Floors(base,rows)
    colors,track=optimize(w,k,greedy['colors'],240,3)
    by_name=dict(zip(merged,colors,strict=True))
    return [by_name[n] for n in names],dict(seed=3,rounds=240,successes=len(track))

def upper_anchored(base,small,F,k):
    from mq_increment_shape import shape
    # Saturation penalties suggested by a previous feasible witness.
    # Not used to prove any lower bound.
    hint={28,132,150,157,166,167}
    terms=[(j,m,F.weight(m)+(j in hint)) for j,m in enumerate(F.slots) if F.weight(m)<m.bit_count()]
    ids=shape(F.G,terms,k)
    merged=b.merge_groups(small,ids)
    rows=list(merged.values())
    greedy=b.solve(rows,10000);b.verify(rows,greedy)
    b.check(greedy['upper']==k,'anchor warm start')
    w=Floors(base,rows)
    colors,track=optimize(w,k,greedy['colors'],90,0)
    by_name=dict(zip(merged,colors,strict=True))
    return [by_name[n] for n in ids],dict(seed=0,rounds=90,successes=len(track))

def certify(name,base,rows):
    target,extra={'all':(12,4),'anchored':(13,6),'line0':(9,2),'line1':(6,3),'line2':(4,0)}[name]
    graph,_=b.graph(rows)
    original=clique(graph,(1<<len(rows))-1)
    b.check(verify_clique(graph,original)==target,'width')
    live,removed,offset=kernel(base,rows,target)
    audit_reduction(base,rows,target,live,removed,offset)
    sub=[rows[i] for i in live]
    f=Floors(base,sub)
    floor=sum(f.weight(m) for m in f.slots)
    for m in f.slots:
        w=f.cache[m];b.check(w&m==w and verify_clique(f.G,w)==f.weight(m),'clique')
    stats=dict(cases=len(rows),width=target,clique=original.bit_count(),
               kernel=len(live),offset=offset,remaining_floor=floor,
               variables=sum(f.weight(m)<min(target,m.bit_count()) for m in f.slots))
    if name=='all':
        colors,stats['upper']=upper_all(base,sub,f,target)
        cuts,_,n=conflicts(f,target,extra-1)
        stats['lower']=verify_cuts(f,target,cuts,extra-1)
    elif name=='anchored':
        colors,stats['upper']=upper_anchored(base,sub,f,target)
        stats['lower']=anchored_bound(f,target,extra-1)
    elif extra:
        lower=all_allocations(f,target,extra-1,200)
        b.check(lower.get('True',0)>0 and 'False' not in lower and 'None' not in lower,'quotas')
        stats['lower']=lower
        solver=CP(f,target,extra,seed=1)
        colors=solver.solve(400)
        b.check(colors is not None,'missing upper witness')
        stats['upper']=dict(nodes=solver.nodes)
    else:
        b.check(not live,'unexpected residual')
        colors=[]
    assignment=expand(rows,live,removed,colors,target)
    cost=sum(map(len,p.shadows(base,rows,assignment).values()))
    b.check(len(set(assignment))==target and cost==offset+price(f,colors)==offset+floor+extra,'witness')
    stats.update(extra=extra,exact_entries=cost,replayed=len(assignment))
    return stats,assignment

def online(source,seal):
    _,_,base,env,starts,old,colors=prepare(source,seal)
    prior=Snapshot.initial(base,[(i,row,()) for i,row in enumerate(old)],colors)
    b.check(prior.cost==46,'starting patches')
    n=len(old);new=[]
    for i,s in enumerate(starts):
        demand,seen=env.requirements(i,s,4)
        new.append((i+n,b.union(old[i],demand),seen))
    def check_all(state):
        for i,r in enumerate(old):
            b.check(state.route[i]==colors[i] and all(state.lookup(i,k)==v for k,v in r.items()),
                    'old action or trace changed')
        for j,r,S in new:
            if j not in state.route:continue
            group=state.branches[state.route[j]]
            b.check(S<=group.subjects and all(state.lookup(j,k)==v for k,v in r.items()),'new')
            b.check(all(k[0] not in S or r.get(k,base.get(k))==v for k,v in group.patch.items()),
                    'implicit defaults')
    rows=prior.anchored_rows(new)
    b.check(b.graph(rows[:3])[0]==[6,5,3],'anchors must already be mutually exclusive')
    info,assignment=certify('anchored',base,rows)
    packed,spent=prior.append_colored(new,assignment)
    b.check(packed.rollback() is prior and packed.cost==info['exact_entries'],'anchored withdrawal')
    check_all(packed)
    info.update(increment=spent,anchors=3,rolled_back=True)
    outcomes={'anchored':info}
    for title,items in [('forward',new),('reverse',new[::-1])]:
        state=prior;costs=[];widths=[]
        for i in range(0,n,200):
            nxt,add=state.append(items[i:i+200])
            b.check(nxt.rollback() is state,'one-step withdrawal')
            costs.append(add);widths.append(len(nxt.branches))
            check_all(nxt);state=nxt
        exact_sum=state.cost
        b.check(exact_sum==46+sum(costs),'accounting')
        # The following synthetic new relation is guaranteed absent.
        delta={(s,('synthetic',)):('fresh',) for s in starts}
        b.check(not set(delta).intersection(base),'synthetic collision')
        after,changes=state.rebase(delta)
        b.check(changes==after.cost-state.cost,'logical patch audit')
        b.check(all(after.lookup(uid,(starts[uid-n],('synthetic',))) is None for uid,r,S in new),
                'novel key')
        b.check(after.rollback() is state,'baseline rollback')
        for _ in costs:state=state.rollback()
        b.check(state is prior,'full rollback')
        outcomes[title]=dict(batch=200,entries=exact_sum,adds=costs,branches=widths,
              checks_per_batch_old=n,checks_new_total=sum(range(200,n+1,200)),
              new_keys=len(delta),new_key_misses_protected=n,extra_tombstones=changes,
              raw_tombstone_cap=len(delta)*widths[-1],rolled_back=True)
    return outcomes

def run(source,sealed):
    result={}
    for key,base,rows in tasks(source,sealed):result[key]=certify(key,base,rows)[0]
    children=[result['line'+str(i)] for i in range(3)]
    fixed=sum(r['exact_entries'] for r in children)
    result.update(pins=[PIN,SEAL,PARSE],child_count=sum(r['width'] for r in children),
                  added=fixed,including_parents=fixed+46,stream=online(source,sealed))
    return result

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
