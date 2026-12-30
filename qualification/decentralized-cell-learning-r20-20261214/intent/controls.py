"""Post-hoc controls for duplicate utterances, local cues and narrow messages."""
from intent import (np, Path, argparse, hashlib, json, GOALS, K, T, HERE, Suite, compiler, tempfile,
                    device, inject, SETS, run, panel, encode, predict)
from repair import features
from world import observe
from itertools import combinations
from collections import Counter

def linear(x,y):
    x=x.astype(float)  # all Gram sums are exact binary64 integers
    t=np.column_stack([np.eye(3)[y//2],np.eye(2)[y%2]])
    return np.rint(np.linalg.solve(x.T@x+32*np.eye(x.shape[1]),x.T@t)*2**24).astype('<i4')

def select(u,n):
    # Lexicographically maximize clean, then minimize extras and writes.
    def best(ids):
        choices=[max(ids,key=lambda c:(*row[c],-c)) for row in u]
        return tuple(map(int,u[np.arange(6),choices].sum(0))),choices
    return max((best(ids) for ids in combinations(range(6),n)),key=lambda a:a[0])

def sensors(s,k,shift):
    z=inject(s,k,SETS[s.goal(k)[0]] if shift else ())
    # A single initial read, excluding both semantic and region indicators.
    return tuple(int(v) for i,v in enumerate(features(GOALS[0],observe(z)).values()) if i not in (14,15,16,17))+(1,)

def utility(s,fn):
    u=np.zeros((6,6,3),dtype=np.int64)
    for k in s.groups['train']:
        for shift in (False,True):
            for msg,v in enumerate(GOALS):
                z=inject(s,k,SETS[s.goal(k)[0]] if shift else ())
                seq,_=device(z,v,fn)
                other=len(set(seq)-set(run.reference(s,k)))
                u[GOALS.index(s.goal(k)),msg]+=[int(not other and s.score(z,k)),-other,-len(seq)]
    return u

def main(s,fn):
    text,i,src,y=panel(s)
    x=np.stack([encode(v) for v in text])
    tr=i<74
    idx=i[~tr]-74
    test=x[~tr]
    target=y[~tr]
    outcome=np.array(json.loads((HERE/'evidence/table.json').read_bytes()))
    w=np.asarray(json.loads((HERE/'evidence/weights.json').read_bytes()),dtype='<i4')
    assert np.array_equal(linear(x[tr],y[tr]),w)
    xt,cid=np.unique(x,axis=0,return_inverse=True)
    count,xid=np.unique(cid[tr],return_index=True)
    shared=np.isin(cid[~tr],count)
    assert sum(shared)==602
    keep=tr & ~np.isin(cid,cid[~tr])
    gram=Counter(zip(cid[tr],y[tr]))
    votes=np.array([[gram[k,h] for h in range(6)] for k in range(len(xt))])
    conflict=int(sum((votes>0).sum(1)>1))
    arms={}
    def report(tag,msg):
        r=dict(intent=int(sum(msg//2==target//2)),region=int(sum(msg%2==target%2)),
               both=int(sum(msg==target)),novel_both=int(sum((msg==target)&~shared)))
        for shift,label in enumerate(['original','joint']):
            p=msg if msg.ndim==1 else msg[:,shift]
            b=outcome[idx,shift,p]
            r[label]=dict(zip(['success','clean','writes','extra','reads'],map(int,b.sum(0))))
            r[label]['novel_clean']=int(sum(b[~shared,1]))
        arms[tag]=r
    full=predict(test,w)
    report('initial',full)
    report('unique',predict(test,linear(x[tr][xid],y[tr][xid])))
    report('global_purge',predict(test,linear(x[keep],y[keep])))
    report('memory',np.where(shared,votes[cid[~tr]].argmax(1),np.bincount(y[tr]).argmax()))
    for omit in (False,True):
        m=np.zeros(len(idx),dtype=int)
        for k in np.unique(cid[~tr]):
            for j in (range(4) if omit else [-1]):
                q=(cid[~tr]==k)&((src[~tr]==j) if omit else True)
                if sum(q)==0:continue
                avail=tr&(cid!=k)&(src!=j)
                m[q]=predict(test[q],linear(x[avail],y[avail]))
        report('purge_one'+('_source' if omit else ''),m)
    report('drop_region',full//2*2)
    report('drop_intent',full%2)
    u=utility(s,fn)
    v=np.zeros_like(u)
    for t,c in zip(target,idx):
        vals=outcome[c].sum(0)
        v[t]+=vals[:,[1,3,2]]*[1,-1,-1]
    maps=[]
    for n in range(1,7):
        (a,seq),(b,ids)=select(u,n),select(v,n)
        report('K'+str(n),np.asarray(seq)[full])
        report('K'+str(n)+'_given',np.asarray(seq)[target])
        maps.append(dict(size=n,train=a,code=seq,posthoc=b,upper_code=ids))
    bounds={}
    yt=np.array([GOALS.index(s.goal(k)) for k in s.groups['train']])
    for mode,lab in enumerate(['original','joint']):
        a,b=(np.array([sensors(s,k,mode) for k in s.groups[part]]) for part in ('train','test'))
        mw=linear(a,yt)
        msg=predict(b,mw)[idx]
        z=outcome[idx,mode,msg]
        keys,which=np.unique(b,axis=0,return_inverse=True)
        optimistic=sum(max(outcome[which==t,mode,:,1].sum(0)) for t in range(len(keys)))*16
        bounds[lab]=dict(unique=len(keys),panel_oracle_clean=int(optimistic),ridge_clean=int(z[:,1].sum()),
                         ridge_extra=int(z[:,3].sum()),ridge_both=int(sum(msg==target)))
    return dict(train_unique=len(count),train_left=int(sum(keep)),conflict=conflict,unique_test=len(np.unique(cid[~tr])),
                novel_trials=int(sum(~shared)),novel_tasks=len(np.unique(idx[~shared])),
                novel_possible=int(outcome[idx[~shared],0,target[~shared],1].sum()),
                arms=arms,codebooks=maps,observations=bounds)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tau')
    p.add_argument('hepta')
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        b=Path(tmp)
        fn,sha=compiler(a.hepta,b)(b/'merged.so',(T/'evidence/merged.hia').read_bytes())
        assert sha==json.loads((HERE/'evidence/results.json').read_bytes())['machine']
        r=main(Suite(a.tau),fn)
    print(json.dumps(r,sort_keys=True,indent=2))
