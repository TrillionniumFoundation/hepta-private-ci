"""Fixed positive-support controls. The decoder is a closed catalogue test."""
from foundation import *
from itertools import combinations
from scipy.optimize import Bounds,LinearConstraint,milp
import warnings

SAMPLE=90467231
LEVELS=(8,12,16,20,24,30)


def code(values,b):
    return np.rint(values*2.**b).astype(np.int64)


def columns(x):
    groups={}
    for j,z in enumerate(x.T):
        groups.setdefault(tuple(z),[]).append(j)
    return list(groups.values())


def sensors(f,models):
    # No target edits or checkpoint labels in the resulting arrays.
    readings=[]
    for o in models.values():
        z=f.H@head(o).T
        s=f.scores(z)
        readings.append(np.stack((s[:,5],(s*f.L).sum(axis=1)),axis=1))
    return np.stack(readings,axis=1)


def criteria(x,h,y,b):
    sets={}
    for label,a in [('input',x),('unit',abs(h))]:
        i,j=np.triu_indices(a.shape[1],1)
        v=code(a,b)
        d=abs(v[:,i]-v[:,j])>4
        if label=='unit':d=np.c_[d,2*abs(v)>4]
        sets[label]=d
    a=code(y,b)
    i,j=np.triu_indices(a.shape[1],1)
    gaps=abs(a[:,i]-a[:,j])>4
    # A single scalar channel with >=4 separated entries suffices for a pair.
    use=np.argmax(gaps.sum(0),axis=1)
    sets['release']=gaps[:,np.arange(len(i)),use]
    return sets


def pick(tasks):
    n=len(tasks['unit'])
    masks=np.column_stack(list(tasks.values())).T.copy()
    keys=np.unique(np.packbits(masks,axis=1),axis=0)
    sets=sorted((int.from_bytes(t.tobytes(),'big')for t in keys),key=lambda t:(t.bit_count(),t))
    if sets[0].bit_count()<4:return None,dict(reason='insufficient separation')
    active=[]
    for t in sets:
        if any((q&t)==q for q in active):continue
        active.append(t)
    z=np.stack([np.frombuffer(t.to_bytes(keys.shape[1],'big'),dtype=np.uint8)for t in active])
    rows=np.unpackbits(z,axis=1)[:,:n]
    # Collapse identical columns. Every column is a physical state, replayed
    # at most once. Identical constraints may still need repeated schedules.
    unique,first,inverse,multiplicity=np.unique(rows.T,axis=0,return_index=True,
                                                return_inverse=True,return_counts=True)
    inverse=inverse.ravel()
    k=len(unique)
    A=unique.T.astype(float)
    limits=Bounds(np.zeros(k),np.minimum(4,multiplicity))
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',RuntimeWarning)
        trial=milp(np.ones(k),bounds=limits,integrality=np.ones(k),
             constraints=LinearConstraint(A,4.,np.inf),
             options={'time_limit':15.,'mip_rel_gap':0.,'threads':1})
    if trial.x is None:return None,dict(reason='no candidate returned')
    raw=np.rint(trial.x).astype(int)
    assert np.all(raw>=0)and np.all(raw<=multiplicity)
    sel=np.concatenate([np.flatnonzero(inverse==i)[:a]for i,a in enumerate(raw)if a])
    assert len(sel)==len(set(sel)) and np.all(masks[:,sel].sum(1)>=4)
    return np.sort(sel),dict(states=len(sel),constraints=len(masks),distinct=len(keys),
                     minimal_constraints=len(active),patterns=k,solver=int(trial.status))


def guarantee(x,h,y,b):
    a=criteria(x,h,y,b)
    v=code(y,b)
    i,j=np.triu_indices(y.shape[1],1)
    pair=(abs(v[:,i]-v[:,j])>4).sum(0)
    return dict(input=int(np.min(a['input'].sum(0))),
        unit=int(np.min(a['unit'].sum(0))),
        release=int(np.min(pair.max(1))),B_only=int(np.sum(pair[:,0]<4)),
        masks_only=int(np.sum(pair[:,1]<4)))


def log_signal(a,b,rng):
    z=code(a,b)
    n=len(a)
    p=z.reshape(n,-1)
    p+=rng.integers(-1,2,p.shape)
    kept=np.ones_like(z,dtype=bool)
    mask=kept.reshape(n,-1)
    for j in range(p.shape[1]):
        first,second=rng.choice(n,2,replace=False)
        mask[first,j]=False
        p[first,j]=0
        p[second,j]+=int(rng.choice((-1,1)))*(1<<(b-4))
    return z,kept


def all_slots(reading,template,b):
    a,m=reading
    gaps=abs(a[:,:,None]-code(template,b)[:,None,:])
    return np.sum((gaps>2)&m[:,:,None],axis=0)<=1


def releases(sensor,catalogue,b):
    a,m=sensor
    gaps=abs(a[:,None,:]-code(catalogue,b))
    return np.all(np.sum((gaps>2)&m[:,None,:],axis=0)<=1,axis=1)


def run_trial(ref,full,h,y,labels,b,seed):
    rng=np.random.default_rng(seed)
    slots=rng.permutation(85)
    signed=rng.choice([-1,1],48)
    perm=rng.permutation(48)
    a=full[:,slots]
    t=front(ref)[perm][:,np.r_[slots,85]]*signed[:,None]
    u=head(ref)[:,np.r_[perm,48]]*np.r_[signed,1.][None,:]
    z=np.tanh(np.column_stack((a,np.ones(len(a))))@t.T)
    view=np.column_stack((z,np.ones(len(z))))@u.T
    assert np.max(abs(z-h[:,perm]*signed))<1.e-12
    base=np.column_stack((h,np.ones(len(h))))@head(ref).T
    assert np.max(abs(base-view))<1.e-12
    q=np.column_stack((np.tanh(view[:,3]*.5),(view[:,:3]*labels[:,1:4]).sum(1)))
    sup=log_signal(q,b,rng)
    output=releases(sup,y,b)
    units=all_slots(log_signal(z,b,rng),np.c_[h,-h],b)
    bus=all_slots(log_signal(a,b,rng),full,b)
    true=perm+48*(signed<0)
    assert units[np.arange(48),true].all() and bus[np.arange(85),slots].all()
    known=np.array_equal(units.sum(1),np.ones(48,dtype=int))
    if known:assert np.array_equal(units.argmax(1),true)
    return dict(output=output,units=int(sum(units.sum(1)==1)),bus=int(sum(bus.sum(1)==1)),
        functional=bool(all(np.array_equal(full[:,allowed],np.tile(full[:,p:p+1],
                   (1,int(allowed.sum()))))for p,allowed in zip(slots,bus,strict=True))))


def catalog(f,w,X):
    models,pins=siblings(f)
    family={**models,'unknown_sum':combo(f)}
    profiles=sensors(f,family)
    split=names(f)
    grp=columns(X[split<64])
    unique=[t[0]for t in grp]
    ambiguous=[g for g in grp if len(g)>1]
    mismatch=sum(int(not np.array_equal(X[:,g],np.tile(X[:,g[0]:g[0]+1],(1,len(g)))))for g in ambiguous)
    x=X[:,unique]
    h=f.H[:,:48]
    index=np.flatnonzero(split<64)
    selected=None
    attempts=[]
    for bits in (24,30):
        subset,p=pick(criteria(x[index],h[index],profiles[index,:-1],bits))
        attempts.append([bits,p])
        if subset is not None:
            selected=index[subset]
            break
    report=dict(attempts=attempts,equivalent=ambiguous,split_mismatch=mismatch,archives=pins)
    if selected is None:return report
    report['panels']=dict(worlds=int(len(np.unique(split[selected]))),
                controls=digest(pack([f.keys[j]for j in selected])))
    d=report['results']={}
    for b in LEVELS:
        g=guarantee(x[selected],h[selected],profiles[selected],b)
        stats=[]
        for i,(k,m)in enumerate(family.items()):
            trial=run_trial(m,X[selected],h[selected],profiles[selected],f.L[selected],b,SAMPLE+i)
            admissible=trial['output']
            assert admissible[i]
            stats.append((int(sum(admissible[:-1])),int(sum(admissible)),trial))
        g.update(closed=sum(t[0]==1 for t in stats[:-1]),
            recognized_sum=stats[-1][1]==1,unknown_rejected=stats[-1][0]==0,
            identified_hidden=min(t[2]['units']for t in stats),
            identified_input=min(t[2]['bus']for t in stats),
            function_safe=sum(t[2]['functional']for t in stats))
        d[str(b)]=g
    return report


if __name__=='__main__':
    f,w=open_train()
    result=catalog(f,w,matrix(f,w))
    print(result['attempts'],result['equivalent'],result.get('results',{}).get('24'))
    save('catalog.json',result)
