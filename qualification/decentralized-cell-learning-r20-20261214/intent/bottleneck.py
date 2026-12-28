"""Fit the sender's message partition on training terminal outcomes only."""
from intent import (np, argparse, Path, HERE, T, GOALS, json, tempfile, compiler, Suite, panel,
                    encode, device, inject, SETS, run, hashlib)
from controls import linear, sensors
from itertools import product


def partitions(n):
    if n==1:
        yield (0,)
        return
    for p in partitions(n-1):
        for j in range(max(p)+2):
            yield p+(j,)

def solutions():
    p=np.asarray(list(partitions(6)))
    assert len(set(map(tuple,p)))==len(p)==203
    assert np.bincount(p.max(1)).tolist()==[1,31,90,65,15,1]
    return p

def combo(v):
    # Reject any dependence on softmax scale. First index breaks ties.
    return v[:,:3].repeat(2,axis=1)+np.tile(v[:,3:],(1,3))

def decode(z,d,p):
    allowed=p[:,z,None]==p[:,None,:]
    # rank the score with the index as a deterministic secondary key
    return np.where(allowed,d[None,:,:],np.iinfo(np.int64).min).argmax(2)

def replay(s,fn):
    train=[]
    for k in s.groups['train']:
        pair=[]
        for idx in ((),SETS[s.goal(k)[0]]):
            row=[]
            for m in GOALS:
                z=inject(s,k,idx)
                seq,n=device(z,m,fn)
                other=len(set(seq)-set(run.reference(s,k)))
                ok=int(s.score(z,k))
                row.append([ok,ok*int(not other),len(seq),other,n])
            pair.append(row)
        train.append(pair)
    saved=json.loads((HERE/'evidence/table.json').read_bytes())
    return np.array(train+saved,dtype=np.int32)

def assess(scores,msg,task,shift,truth):
    result={}
    for mode,label in enumerate(['original','joint']):
        q=shift==mode
        rows=scores[task[q],mode,msg[q]]
        vals=list(map(int,rows.sum(0)))
        result[label]=dict(zip(['success','clean','writes','extra','device_reads'],vals))
        result[label]['both']=int(sum(msg[q]==truth[q]))
        result[label]['by_task']=[int(rows[task[q]==i,1].sum()) for i in range(74,114)]
    return result

def experiment(s,fn):
    text,i,j,y=panel(s)
    keys=s.groups['train']+s.groups['test']
    obs=np.array([[sensors(s,k,m) for m in (False,True)] for k in keys])
    x=np.stack([encode(v) for v in text])
    _,ids=np.unique(x,axis=0,return_inverse=True)
    p=solutions()
    trials=replay(s,fn)
    label=np.array([GOALS.index(s.goal(k)) for k in keys])
    assert np.array_equal(label[i],y)
    record={}
    for version in ('normal','purged'):
        ok=~np.isin(ids,ids[i>=74]) if version=='purged' else np.ones(len(ids),bool)
        d=np.zeros((114,2,5),dtype=np.int64)
        a=np.zeros((len(y),5),dtype=np.int64)
        for h in range(6):
            keep=np.arange(len(keys))<74
            if h!=5:
                keep &= np.arange(len(keys))%5!=h
                test=(np.arange(len(keys))<74)&(np.arange(len(keys))%5==h)
            else:
                test=~keep
            active=keep[i]&ok
            wb=linear(obs[keep].reshape(-1,18),label[keep].repeat(2))
            wa=linear(x[active],y[active])
            d[test]=obs[test]@wb
            a[test[i]]=x[test[i]]@wa
        # Blind to labels in all test tasks until codebooks are frozen.
        task=i.repeat(2)
        shift=np.tile([0,1],len(i))
        seen=task<74
        truth=y.repeat(2)
        z=combo(a.repeat(2,axis=0)).argmax(1)
        score=combo(d[task,shift])
        choice=decode(z[seen],score[seen],p)
        merit=trials[task[seen],shift[seen],choice].sum(1)
        selected=[]
        for k in range(6):
            idx=np.where(p.max(1)==k)[0]
            winner=max(idx,key=lambda r:(merit[r,1],-merit[r,3],-merit[r,2]))
            selected.append(winner)
        # Centralized and residual controls.
        dual=np.column_stack([x.repeat(2,axis=0),obs[task,shift,:-1]]).astype(float)
        pool=seen & ok.repeat(2)
        joint=linear(dual[pool],truth[pool])
        target=np.column_stack([np.eye(3)[y//2],np.eye(2)[y%2]]).repeat(2,axis=0)
        receiver=obs[task,shift]@wb
        xp=x.repeat(2,axis=0).astype(float)
        u=xp[pool]
        v=target[pool]*2**24-receiver[pool]
        delta=np.rint(np.linalg.solve(u.T@u+32*np.eye(u.shape[1]),u.T@v)).astype(np.int64)
        fixed=score.argmax(1)
        preds=dict(language=z,device=fixed,language_goal=z//2*2+fixed%2,language_region=fixed//2*2+z%2,
            sum_scores=(combo(a.repeat(2,axis=0))+score).argmax(1),
            centralized=combo(dual@joint).argmax(1),residual=combo(receiver+xp@delta).argmax(1))
        subset=~seen
        def rate(m):
            return assess(trials,m,task[subset],shift[subset],truth[subset])
        res={name:rate(m[subset]) for name,m in preds.items()}
        codes=[]
        rng=np.random.default_rng(101)
        wire=z[subset].reshape(-1,2)
        assert np.array_equal(wire[:,0],wire[:,1])
        bad=rng.permutation(wire).reshape(-1)
        for idx in selected:
            chosen=p[idx:idx+1]
            def via(t):return decode(t,score[subset],chosen)[0]
            sent=via(wire.ravel())
            codes.append(dict(book=p[idx].tolist(),train=merit[idx].tolist(),test=rate(sent),
                        miswired=rate(via(bad)),ideal=rate(via(truth[subset]))))
        assert codes[0]['test']==res['device'] and codes[-1]['test']==res['language']
        record[version]=dict(baselines=res,codes=codes,rows=int(active.sum()),
            device_q24=wb.tolist(),sender=hashlib.sha256(wa.tobytes()).hexdigest())
    return record

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tau')
    p.add_argument('hepta')
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        b=Path(tmp)
        fn,sha=compiler(a.hepta,b)(b/'merged.so',(T/'evidence/merged.hia').read_bytes())
        assert sha==json.loads((HERE/'evidence/results.json').read_bytes())['machine']
        r=experiment(Suite(a.tau),fn)
    print(json.dumps(r,sort_keys=True,indent=2))
