"""Same membership checks and repair budget for the two branches."""
from inverse import (np,F,BASE,instance,retry,propose,check,Counter,clock,tag,
                     singleton,serial,RADIUS,search,UNIT)
from sparse import Graph,HEAD,D,GAP,W,MASK
from splice import repair
from guard import verify
from joint import direct_bound,Game,WIDE,retime

PREFIX=('edit','bp')
LEVELS=('base','local','fee','joint','flow')
ARMS=('e6','proposal')+tuple(m+'_'+k for m in PREFIX for k in LEVELS)
PAID=ARMS[2:]

def attempt(p,t,mode):
    book=[]
    start=clock()
    graph=None
    seed=None
    for index,name in enumerate(LEVELS[:-1]):
        meta={}
        d=None
        issue=None
        try:
            if index==0:
                x,note=propose(p,t,'direct' if mode=='edit' else 'first')
                meta=dict(calls=note.get('calls',0))
                if x is not None:
                    d=np.r_[np.zeros(D),x.ravel()]
            else:
                if graph is None:
                    graph=Graph(p,t)
                calls=graph.calls
                if index<=2:
                    if mode=='edit':
                        d,meta=graph.local(index==2)
                        if index==1:
                            seed=d
                    else:
                        d,meta=graph.train(MASK if index==2 else HEAD,index==2)
                else:
                    if seed is None:
                        seed=graph.local(False)[0]
                    if mode=='edit':
                        d,ids=graph.fixed(seed,28)
                    else:
                        ids=graph.choose(seed,28)
                        d,meta=graph.train(ids)
                    meta['support']=tag(ids.tolist())
                meta['forwards']=graph.calls-calls
        except (RuntimeError,np.linalg.LinAlgError,FloatingPointError) as err:
            issue=type(err).__name__
            d=None
        ok,info=verify(p,t,d) if d is not None else (False,dict(reason=issue or 'no hit'))
        end=clock()
        book.append(dict(level=name,ok=ok,info=info,meta=meta,ns=end-start))
        start=end
        if ok:
            break
    return book

def run(p,old,batch,goal,mode):
    tic=clock()
    logs={}
    def append(t):
        logs[t]=attempt(p,t,mode)
        return logs[t][-1]['ok']
    for w,t in batch:
        if t!=old:
            append(t)
    wall=clock()-tic
    proof=[]
    for w,t in batch:
        if t!=old:
            proof.append(logs[t])
    stages=[]
    fallback={}
    for k,name in enumerate(LEVELS[:-1]):
        mask=tuple(t==old or any(row['ok'] for row in logs[t][:k+1]) for _,t in batch)
        spent=sum(row['ns'] for rows in proof for row in rows[:k+1])
        overhead=wall-sum(row['ns'] for rows in proof for row in rows)
        if all(mask):
            stages.append((batch,goal,spent+overhead))
        else:
            if mask not in fallback:
                tic=clock()
                selected,b,j=retry(p,old,batch,mask)
                fallback[mask]=(selected,b,clock()-tic)
            selected,b,extra=fallback[mask]
            stages.append((selected,b,spent+overhead+extra))
    total=wall
    pairs=[]
    after=batch
    if not all(mask):
        tic=clock()
        after,pairs=repair(p,batch,{t:m for (_,t),m in zip(batch,mask,strict=True)},append)
        if after:
            validation=direct_bound(Game(p,retime(p,old)),old,after,WIDE)
            assert validation==goal
            total+=clock()-tic
            stages.append((after,goal,total))
        else:
            selected,b,extra=fallback[mask]
            stages.append((selected,b,total+clock()-tic+extra))
    else:
        stages.append((batch,goal,total))
    stats=Counter()
    original={t for _,t in batch if t!=old}
    for t,rows in logs.items():
        role='target' if t in original else 'alternative'
        stats[role]+=1
        last=rows[-1]
        if last['ok']:
            stats[role+'_'+last['level']]+=1
            stats[role+'_passed']+=1
        for row in rows:
            stats['bp_calls']+=row['meta'].get('calls',0)
            stats['over_budget']+=int(row['info'].get('reason')=='radius')
    stats['attempted_flow']=int(not all(mask))
    stats['accepted_flow']=int(not all(mask) and after is not None)
    stats['pairs']=len(pairs) if after is not None else 0
    for lev,(selected,b,_) in zip(LEVELS,stages,strict=True):
        stats[lev+'_unchanged']=int(selected==singleton(old))
        stats[lev+'_success']=int(selected==batch or (lev=='flow' and after is not None))
        stats[lev+'_changed']=sum(int(t!=old) for _,t in selected)
        stats[lev+'_lower_lost']=int(b<goal)
        stats[lev+'_loss_recovered']=int(b>=goal and stages[0][1]<goal)
        stats[lev+'_worse_floor']=int(b<stages[0][1])
    entries=[dict(tree=tag(serial(singleton(t))),original=t in original,
               rows=[{k:v for k,v in entry.items() if k!='ns'} for entry in rows]) for t,rows in logs.items()]
    return stages,stats,dict(entries=entries,pairs=pairs)

def job(i,p,kind):
    tic=clock()
    old,batch,goal=search(p,kind)
    elapsed=clock()-tic
    plans=dict(e6=singleton(old),proposal=batch)
    lower=dict(e6=0,proposal=int(goal*UNIT//1))
    costs=dict(search=elapsed)
    counts=dict(zero_floor=int(goal==0),mixed=int(len(batch)>1))
    proofs={}
    for m in PREFIX[::1 if i%2 else -1]:
        stages,tallies,proofs[m]=run(p,old,batch,goal,m)
        for k,(selected,b,duration) in zip(LEVELS,stages,strict=True):
            key=m+'_'+k
            plans[key]=selected
            lower[key]=int(b*UNIT//1)
            costs[key]=duration
        counts.update({m+'_'+k:int(v) for k,v in tallies.items()})
    assert min(lower.values())>=0 and set(plans)==set(ARMS)
    return dict(plans=plans,lo=lower,costs=costs,proofs=proofs,counts=counts)

if __name__=='__main__':
    p=instance()[0]
    t=job(59,p,'full')
    for key in ('counts','costs','lo'):
        print(key,t[key])
    for m in PREFIX:
        print(m,t['proofs'][m]['pairs'])
