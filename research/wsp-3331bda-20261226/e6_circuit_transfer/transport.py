"""Replay true gauges, input equivalences, and a diagnostic code on TRAIN."""
from signatures import *
from native import Bench,RELEASED
from scipy.optimize import linprog


def certificate(X):
    i,j=np.triu_indices(X.shape[1],1)
    # Strongest adversary discriminates all genuinely different input pairs.
    A=(X[:,i]!=X[:,j]).astype(np.int64)
    proposal=linprog(-4*np.ones(A.shape[1]),A,np.ones(len(X)),method='highs')
    assert proposal.success
    q=np.floor(np.maximum(0,proposal.x)*100000).astype(np.int64)
    m=int(max(A@q));s=int(q.sum())
    rows=[[int(i[k]),int(j[k]),int(q[k])]for k in np.flatnonzero(q)]
    return dict(total=s,per_probe=m,lower=(4*s+m-1)//m,rows=rows)


def exact_readings(w,f,model,slots):
    actor=w.Policy(model)
    y=[]
    for i in slots:
        name,tag,row=f.keys[i].split(':')
        cfg=w.entries[name][1]
        v=actor.predict(cfg['public'],cfg['states'][int(row)])['q']
        y.append([float(v[5]),float(np.asarray(v)[f.L[i]].sum())])
    return np.asarray(y)


def four(f,w,cold,all_models):
    # Choose by registered models only. Four controls, not four scalar reads.
    index=np.flatnonzero(names(f)<64)
    y=sensors(f,cold)[index]
    z=sensors(f,all_models)[index]
    assert np.all(f.L[:,[0,4,5]])
    i,j=np.triu_indices(len(cold),1)
    gaps=abs(y[:,i]-y[:,j])
    # Select a common observable channel for each pair with largest median gap.
    channel=np.argmax(np.max(gaps,axis=0),axis=1)
    k=np.argsort(-np.min(gaps[:,np.arange(len(i)),channel],axis=1),kind='stable')[:4]
    assert len(set(k))==4
    use=index[k]
    calc=z[k]
    actual=np.stack([exact_readings(w,f,m,use)for m in all_models.values()],axis=1)
    assert np.max(abs(calc-actual))<1.e-12
    i,j=np.triu_indices(len(all_models),1)
    results={}
    for b in LEVELS:
        q=code(actual,b)
        d=(abs(q[:,i]-q[:,j])>4).sum(0)
        gap=abs(q-code(calc,b))
        matched=[]
        for m in range(len(all_models)):
            obs=log_signal(actual[:,m],b,np.random.default_rng(39102+m))
            matches=releases(obs,calc,b)
            assert matches[m]
            matched.append(int(sum(matches[:-1])))
        results[b]=dict(neighbor=int(np.min(d.max(1))),B_only=int(np.sum(d[:,0]<4)),
                  masks_only=int(np.sum(d[:,1]<4)),max_code_difference=int(gap.max()),
                  single=sum(i==1 for i in matched[:-1]),unknown_matches=matched[-1])
    return dict(selection=digest(pack([f.keys[i]for i in use])),
                worlds=int(len(set(names(f)[use]))),precision=results)


def variants(f,w,X,models):
    rng=np.random.default_rng(24159297)
    bench=Bench(f,w)
    out={}
    for k,src in models.items():
        base=bench.run(src,k if k in RELEASED else None)
        a=front(src);u=head(src)
        p=rng.permutation(48)
        signs=rng.choice((-1.,1.),48)
        t=a[p]*signs[:,None]
        v=u[:,np.r_[p,48]]*np.r_[signs,1.]
        gauged=merge(f.parent,t,v)
        g=bench.run(gauged)
        x=front(src)
        x[:,5]+=.5*x[:,6]
        x[:,85]+=x[:,[9,10,11]]@X[0,[9,10,11]]
        x[:,[6,9,10,11]]=0.
        folded=merge(f.parent,x,u)
        r=bench.run(folded)
        # A folded constant needs to be checked across whole schedules.
        for graph,o,_ in w.entries.values():
            pub=o['public']
            assert np.array_equal(X[0,[9,10,11]],np.asarray([pub[i]for i in
                              ('latency_price','repair_price','failure_probability')]))
        out[k]=dict(base=base,gauge_same=g['pmf']==base['pmf'],
                    fold_same=r['pmf']==base['pmf'],
                    gauge_same_reach=(g['novel'],g['omitted'])==(base['novel'],base['omitted']),
                    fold_same_reach=(r['novel'],r['omitted'])==(base['novel'],base['omitted']),
                    folded_zeros=int(np.count_nonzero(a[:,[6,9,10,11]])))
    return out


if __name__=='__main__':
    f,w=open_train()
    X=matrix(f,w)
    models,_=siblings(f)
    all_models={**models,'sum':combo(f)}
    proof=certificate(X[names(f)<64])
    print('proof',proof,flush=True)
    save('lower.json',proof)
    panel=four(f,w,models,all_models)
    print('four',panel,flush=True)
    save('four.json',panel)
    response=variants(f,w,X,all_models)
    print('versions',[(k,r['gauge_same'],r['fold_same'],r['base']['changes'],
                     r['base']['J'],r['base']['mingap'])for k,r in response.items()],flush=True)
    save('versions.json',response)
