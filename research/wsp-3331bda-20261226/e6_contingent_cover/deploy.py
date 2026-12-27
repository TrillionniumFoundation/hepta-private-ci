"""Re-use actual admitted E6s. Zero training unless the cache cannot certify the plan."""
from pool import (F,np,serial,tag,singleton,Counter,run,retime,Game,Graph,
                  verify,search,clock,UNIT,WIDE,direct_bound)
from rounds import refine,reduced,Constraints,Ordered,solve,M
from mix import Union

MODES=('edit','bp')
ARMS=('e6','search','edit_prior','edit','bp_prior','bp')
UNIT_GAIN=UNIT

def shortcut(p,old,batch,goal,mode,valid,current):
    traces=Union(p,batch)
    reasons=[]
    g=Game(p,retime(p,old))
    if traces.size()>256 or not all(t.path in g.fees for t in traces.table):
        return None,dict(stage='domain')
    s=Constraints(p,old,batch)
    ordered=Ordered(s)
    ids=[s.idx[t] for t in valid]
    missing=[t for w,t in batch if t not in set(valid)]
    trials=[]
    def approve(x,stage,proof):
        chosen=s.pack(x)
        assert len(chosen)<=len(batch) and all(s.idx[t] in ids for _,t in chosen)
        exact=s.direct(x)
        ok,test=ordered.fixed(s.costs(x),goal,M)
        assert ok
        return chosen,dict(stage=stage,summary=proof,extra=trials,common=str(exact),
                            evidence=test,support=len(chosen),attempts=reasons)

    def one(i):
        return [M*int(i==j) for j in range(s.n)]
    if len(current)==1 and current[0][1] in s.idx:
        k=s.idx[current[0][1]]
        if k in ids:
            ids.remove(k)
            ids.insert(0,k)
    for j in ids:
        ok,test=ordered.fixed(s.A[:,:,:,j],goal)
        reasons.append(dict(j=j,proof=test))
        if ok:
            return approve(one(j),'one',dict(j=j))
    def mix(fresh):
        if len(ids)<2:
            return None
        lo,x,meta=solve(s,ids)
        ok,test=ordered.fixed(s.costs(x),goal,M)
        details=dict(ids=ids.copy(),lower=str(lo),dual=meta,initial=test)
        if not ok:
            x,details['repair']=refine(ordered,x,ids,goal)
        if x is None:
            reasons.append(details)
            return None
        stage=('patch' if fresh else ('transfer' if not ok else 'mixture'))
        return approve(x,stage,details)

    out=mix(False)
    if out is not None:
        return out
    for t in missing:
        j=s.idx[t]
        z=Graph(p,t)
        try:
            d,S=reduced(z)
            calls=z.calls
            md={}
            if mode=='bp':
                d,md=z.train(S)
        except (RuntimeError,np.linalg.LinAlgError,FloatingPointError) as err:
            trials.append(dict(j=j,ok=False,reason=type(err).__name__))
            continue
        ok,info=verify(p,t,d) if d is not None else (False,dict(reason='no trained iterate'))
        trials.append(dict(j=j,ok=ok,mask=tag(S.tolist()),selector=calls,training=md,receipt=info))
        if not ok:
            continue
        ids.append(j)
        if len(ids)==len(batch):
            assert {s.idx[t] for _,t in batch}==set(ids)
            x=[0]*s.n
            for w,u in batch:
                assert M%w.denominator==0
                x[s.idx[u]]=int(w*M)
            return approve(x,'patch',dict(original=True))
        if ordered.fixed(s.A[:,:,:,j],goal)[0]:
            return approve(one(j),'patch',dict(j=j))
        out=mix(True)
        if out is not None:
            return out
    return None,dict(stage='failed',attempts=reasons,extra=trials)

def job(i,p,kind):
    tic=clock()
    old,batch,goal=search(p,kind)
    elapsed=clock()-tic
    plans=dict(e6=singleton(old),search=batch)
    lower=dict(e6=0,search=int(goal*UNIT_GAIN//1))
    costs=dict(search=elapsed)
    counts=Counter(zero=int(goal==0),proposed_parts=len(batch))
    proofs={}
    for mode in MODES[::1 if i%2 else -1]:
        stages,tally,log=run(p,old,batch,goal,mode)
        prev,b,paid=stages[-1]
        key=mode+'_prior'
        plans[key]=prev
        lower[key]=int(b*UNIT_GAIN//1)
        costs[key]=paid
        if b>=goal:
            new=prev
            more=0
            meta=dict(stage='prior')
        else:
            start=clock()
            allowed={z['tree'] for z in log['entries'] if z['original'] and z['rows'][-1]['ok']}
            valid=[t for _,t in batch if t==old or tag(serial(singleton(t))) in allowed]
            new,meta=shortcut(p,old,batch,goal,mode,valid,prev)
            counts[mode+'_lost']+=1
            if new is None:
                new=prev
            else:
                counts[mode+'_recovered']+=1
                counts[mode+'_same']+=int(new==prev)
                b=goal
            more=clock()-start
        plans[mode]=new
        costs[mode]=paid+more
        lower[mode]=int(b*UNIT_GAIN//1)
        extra=meta.get('extra',[])
        counts[mode+'_'+meta['stage']]+=1
        counts[mode+'_prior_targets']+=tally['target']
        counts[mode+'_prior_attempts']+=tally['target']+tally['alternative']
        counts[mode+'_prior_accepted']+=tally['target_passed']+tally['alternative_passed']
        counts[mode+'_extra']+=len(extra)
        counts[mode+'_accepted']+=sum(int(z['ok']) for z in extra)
        counts[mode+'_new_bp']+=sum(z.get('training',{}).get('calls',0) for z in extra)
        counts[mode+'_prior_bp']+=tally['bp_calls']
        counts[mode+'_parts']+=len(new)
        counts[mode+'_saved']+=len(batch)-len(new)
        assert lower[mode]>=lower[key] and len(new)<=len(batch)
        proofs[mode]=dict(prior=tag(log),decision=meta)
    counts['different']=int(plans['edit']!=plans['bp'])
    return dict(plans=plans,lo=lower,proof=proofs,counts=counts,costs=costs)
