"""Sealed predictions. Does not read target data or raw records."""
import zlib,base64
from learn import *
def encode(x):
    return base64.b64encode(zlib.compress(np.ascontiguousarray(x).tobytes(),9)).decode()
def decode(s,dtype,shape):
    return np.frombuffer(zlib.decompress(base64.b64decode(s,validate=True)),dtype).reshape(shape)

def forecast(year,n,qs,observed,eta,field):
    family=Family(n,qs,observed,eta)
    k,h,rejections=family.promote()
    data=dict(order=k,rejections=rejections,received=len(qs),eta=eta,queries=list(qs),values=list(observed))
    if k is None:return data
    limits,duals=family.bounds(HOLD)
    w=field.encode(YEARS.index(year),h)
    v=field.score(w)
    idx=YEARS.index(year)
    predicted=v[idx,HOLD]
    hihat=INC[HOLD]@h
    assert abs(predicted-hihat).max()<.5
    certain=limits[:,0]==limits[:,1]
    rounded=np.rint(predicted).astype(int)
    assert np.array_equal(rounded[certain],limits[certain,0])
    out=dict(physical=rounded,algebra=np.rint(hihat).astype(int),
             midpoint=(limits[:,0]+limits[:,1])//2,memorize_zero=np.zeros(len(HOLD),int))
    out.update(inclex(n,dict(zip(qs,observed))))
    data.update(limits=limits.tolist(),duals=encode(duals.astype('<i8')),
         predictions={a:b.astype(int).tolist() for a,b in out.items()},weights=encode(w),
         histogram=h.tolist(),integral=bool(abs(h-np.rint(h)).max()<1e-7),
         max_score_error=float(abs(predicted-hihat).max()),support=int((h>1e-6).sum()),
         foreign_logits=float(np.abs(np.delete(v,idx,axis=0)).max()),
         native_formula_changes=int(np.count_nonzero(out['physical']!=out['algebra'])))
    return data

def year_actions(year,n,probe):
    f=Physical()
    candidates={}
    receipt=[]
    prev=np.zeros(len(HOLD),bool)
    old=np.zeros(len(HOLD),int)
    def publish(label,q,y):
        r=forecast(year,n,q,y,0,f)
        assert r['order'] is not None
        cert=np.array(r['limits'])
        sure=cert[:,0]==cert[:,1]
        assert np.all(~prev|sure) and np.array_equal(cert[prev,0],old[prev])
        old[:]=cert[:,0]
        prev[:]=sure
        positions=decode(r['weights'],'<f4',(3,M))
        r['public_count']=int(sure.sum())
        r['changed']=int((positions!=f.w).sum())
        receipt.append(f.w.copy())
        f.w=positions.copy()
        candidates[label]=r
    for k in (1,2,3):
        q=[m for m in PROBES if m.bit_count()<=k]
        y=[probe[t] for t in q]
        publish('degree'+str(k),q,y)
    # Every new window decision uses bounds from previously received counts only.
    choice=[]
    for step in range(3):
        pending=[u for u in WINDOWS if u not in q]
        limits,_=Family(n,q,y,0).bounds(pending)
        gain=-np.diff(limits,axis=1).ravel()
        best=int(np.argmin(gain))
        if gain[best]==0:break
        next_q=pending[best]
        choice.append([next_q,int(-gain[best])])
        q=q+[next_q]
        y=y+[probe[next_q]]
        publish('window'+str(step+1),q,y)
    final=list(candidates)[-1]
    for prior in reversed(receipt):f.w=prior
    assert not f.w.any()
    clean=[probe[m] for m in PROBES]
    missing=[m for i,m in enumerate(PROBES) if i%4!=3]
    candidates['missing']=forecast(year,n,missing,[probe[m] for m in missing],0,f)
    wrong=clean.copy()
    i=next(i for i,v in enumerate(clean) if v<n)
    wrong[i]+=1
    candidates['one_unknown']=forecast(year,n,PROBES,wrong,1,f)
    candidates['one_ignored']=forecast(year,n,PROBES,wrong,0,f)
    # One deliberately incorrect reading per triple, with location cycling.
    votes=np.tile(np.array(clean)[:,None],(1,3))
    votes[np.arange(len(clean)),np.arange(len(clean))%3]+=1
    med=np.median(votes,axis=1).astype(int).tolist()
    assert med==clean
    return dict(n=n,windows=choice,final=final,arms=candidates,rollback=True,
                median_equals_clean=True,corrupted_mask=PROBES[i])

def shadow():
    a=np.zeros(M,dtype=int)
    b=a.copy()
    for v in range(16):
        if v.bit_count()%2:b[v]=1
        else:a[v]=1
    left,right=INC@a,INC@b
    assert np.array_equal(left[PROBES],right[PROBES])
    assert left[15]!=right[15] and int(a.sum())==int(b.sum())==8
    out=[]
    for q in [PROBES,PROBES+[15]]:
        v,_=Family(8,q,left[q],0).bounds(HOLD)
        out.append(dict(uncertain=int((v[:,1]>v[:,0]).sum()),
                        width_at_31=int(v[HOLD.index(31),1]-v[HOLD.index(31),0])))
    return dict(tied=len(PROBES),different_hold=int(np.sum(left[HOLD]!=right[HOLD])),
                before_after=out,outside_window_counts=[int(left[15]),int(right[15])])

def run(probes):
    assert probes['masks']==PROBES+WINDOWS
    results={}
    for y in YEARS:
        n=probes['totals'][str(y)]
        observed=dict(zip(probes['masks'],probes['feedback'][str(y)]))
        results[str(y)]=year_actions(y,n,observed)
    return dict(years=results,hold=HOLD,shadow=shadow())
if __name__=='__main__':
    verify()
    out=run(json.loads(Path('PROBES.json').read_bytes()))
    save('DECISIONS.json',out)
    save('FREEZE.json',{name:digest(Path(name).read_bytes()) for name in ['LOCK.json','PROBES.json','DECISIONS.json']})
