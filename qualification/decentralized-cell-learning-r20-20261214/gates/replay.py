"""Five arrivals and five revocations. Frequency summaries and deterministic readbacks."""
from model import *
import json,argparse
from collections import Counter

BASELINE=['frozen','linear','refit','direct48','direct96','bp48','bp96','NN']
MEMORY=['point','full','multi']
ORDERS=[1,3,0,4,2]

def old_predictions(u,raw):
    a,b=raw
    # A 61-bit row makes the old ReLU and input skip both Q24.
    return integer_scores(u,raw).argmax(1)

def validate(u,base,grown):
    a,b=grown
    assert np.array_equal(a[:,:48],base[0]) and np.array_equal(b[:110],base[1])
    h=a[:,48:]
    assert np.all(np.abs(h)<=61) and np.array_equal(h,np.rint(h))
    # Every operation here is an integer of absolute value far below 2**53.
    assert (u@h<=0).all()
    assert max(np.max(np.abs(np.rint(z*Q))) for z in (a,b))<2**31

def ceiling(x,y,base,old,new):
    keys0=keys(x[old])
    labels=score(x[old],base).argmax(1)
    known=dict(zip(keys0,labels))
    seen=keys(x[new])
    states=Counter(seen)
    counts=Counter(zip(seen,y[new]))
    totals=Counter()
    for k,n in states.items():
        if k in known:
            totals['shared_rows']+=n
            totals['shared_hits']+=counts[k,known[k]]
        else:
            totals['novel_states']+=1
            totals['novel_rows']+=n
            totals['novel_hits']+=max(counts[k,t] for t in range(int(y.max())+1))
    totals['upper']=totals['novel_hits']+totals['shared_hits']
    return dict(totals)

def revoke(name,blocks,u,T,base,epochs):
    begin=time.process_time_ns()
    active={j:ids for j,ids in enumerate(blocks[1:])}
    old=blocks[0]
    trace=[]
    cost=0
    for k in ORDERS:
        del active[k]
        start=time.process_time_ns()
        m=fit(name,base,old,np.concatenate(list(active.values())),u,T,epochs) if active else base
        cost+=time.process_time_ns()-start
        validate(u[old],base,m)
        # Independent reconstruction from a fresh base and a reselected ledger in order.
        again=direct(u[old],T[old])
        live=[ids for j,ids in enumerate(blocks[1:]) if j not in ORDERS[:len(trace)+1]]
        if live:again=fit(name,again,old,np.concatenate(live),u,T,epochs)
        assert sha(m)==sha(again)
        trace.append(sha(m))
    assert sha(base)==trace[-1]
    return trace,cost

def trial(panel,f,methods):
    x,y,splits,owners=cases(panel)
    _,blocks,test=splits[f]
    old=blocks[0]
    fresh=np.concatenate(blocks[1:])
    assert not np.intersect1d(keys(x[test]),keys(x[np.concatenate(blocks)])).size
    u=inputs(x)
    T=np.eye(y.max()+1)[y]
    epochs=16 if panel=='agent' else 64
    start=time.process_time_ns()
    base=direct(u[old],T[old])
    cost=time.process_time_ns()-start
    old_pred=score(u[old],base).argmax(1)
    old_q=old_predictions(u[old],base)
    limit=ceiling(u,y,base,old,fresh)
    res=dict(panel=panel,fold=f,old=len(old),new=len(fresh),test=len(test),base=sha(base),base_cpu_ns=cost,
             old_q_diff=int(sum(old_pred!=old_q)),upper=limit)
    measures={}
    for name in methods:
        m=base
        pending=[]
        post=pre=train_cpu=0
        trace=[]
        for block in blocks[1:]:
            pre+=int((score(u[block],m).argmax(1)==y[block]).sum())
            pending.append(block)
            start=time.process_time_ns()
            m=fit(name,base,old,np.concatenate(pending),u,T,epochs)
            train_cpu+=time.process_time_ns()-start
            if name in MEMORY:validate(u[old],base,m)
            post+=int((score(u[block],m).argmax(1)==y[block]).sum())
            trace.append(sha(m))
        start=time.process_time_ns()
        pred=score(u[test],m).argmax(1)
        predict_cpu=time.process_time_ns()-start
        prev=score(u[old],m).argmax(1)
        recent=score(u[fresh],m).argmax(1)
        held=(pred==y[test])
        if name in MEMORY:assert np.array_equal(prev,old_pred)
        kept=int((recent==y[fresh]).sum())
        if name=='point':
            assert kept==limit['upper'] and m[0].shape[1]==48+limit['novel_states']
        if name in MEMORY:assert kept<=limit['upper']
        entry=dict(pre=pre,post=post,retained=kept,old_changes=int((prev!=old_pred).sum()),old_hits=int((prev==y[old]).sum()),
                  hits=int(held.sum()),held_pred=pred.astype('u1').tobytes().hex(),weights=trace,
                  extra=int((held*(y[test]>=8)).sum()) if panel=='digits' else int(((pred!=0)&(y[test]==0)).sum()),
                  bytes=sum(z.nbytes for z in m),width=m[0].shape[1] if name!='NN' else -1,fit_ns=train_cpu,query_ns=predict_cpu)
        if name in MEMORY:
            entry['withdrawals'],entry['withdraw_ns']=revoke(name,blocks,u,T,base,epochs)
            qi=integer_scores(u[test],m).argmax(1)
            entry['q_changed']=int((pred!=qi).sum())
            entry['q_hits']=int((qi==y[test]).sum())
            act=(u[test]@m[0][:,48:] > 0).any(1)
            entry['reached']=int(act.sum())
        measures[name]=entry
    return dict(**res,models=measures)

def no_times(res):
    return {k:(no_times(v) if isinstance(v,dict) else v) for k,v in res.items() if not k.endswith('_ns')}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('panel',choices=['digits','agent'])
    p.add_argument('--methods',default=','.join(BASELINE+MEMORY))
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    methods=args.methods.split(',')
    data=[]
    for f,parts,te in cases(args.panel)[2]:
        row=trial(args.panel,f,methods)
        data.append(row)
        print(args.panel,f,flush=True,file=sys.stderr)
    if args.verify:
        old=json.loads((HERE/(args.panel+'.json')).read_text())
        assert list(map(no_times,old))==list(map(no_times,data))
        print('verified',args.panel)
    else:print(json.dumps(data,indent=2,sort_keys=True))
