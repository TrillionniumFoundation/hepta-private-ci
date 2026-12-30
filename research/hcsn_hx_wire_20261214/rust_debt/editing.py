"""Exercises the native reversible patch on the frozen two-endpoint boundary features."""
from compare import np,pack,unpack,raw_layers,arc,TASKS,evaluate,loss,digest,N,HERE,maxabs


def features(p,k,x):
    b=raw_layers(p,k,x)[1]
    z=(b-arc.B0)/arc.DB
    return np.column_stack((z.mean(1),z[:,-1],np.ones(len(z))))


def patch(native,p,sets):
    matrices=[features(p,k,sets[k][0][0]) for k in TASKS]
    f=np.concatenate(matrices)
    y=np.concatenate([sets[k][0][1] for k in TASKS])
    w=np.vstack((p['out'],p['bias']))
    logits=f@w
    deficit=logits.max(1)-logits[np.arange(len(y)),y]
    order=np.argsort(np.where(deficit>0,deficit,np.inf))
    candidates=[]
    pool=np.arange(len(y))
    for i in order[:32]:
        if not np.isfinite(deficit[i]) or deficit[i]<=0.:
            break
        src=pool[(pool!=i)&(pool<len(matrices[0]))]
        other=pool[(pool!=i)&(pool>=len(matrices[0]))]
        keep=np.r_[src[:8],other[:8]]
        guard=np.r_[src[8:88],other[8:88]]
        req=np.vstack((f[i],f[keep],f[guard]))
        shift=deficit[i]+.001
        def invoke(amount,cap,keys):
            r=native.run('edit',p,np.r_[y[i],amount,cap,len(keep),keys.ravel()])
            assert len(r)==1+2*N and r[N+1:].tobytes()==pack(p).tobytes()
            if not r[0]:
                assert r[1:N+1].tobytes()==pack(p).tobytes()
            return bool(r[0]),unpack(r[1:N+1])
        ok,next_p=invoke(shift,.1,req)
        candidates.append([int(i),float(shift),ok])
        if ok:
            break
    else:
        return dict(candidates=candidates,accepted=False)
    for amount,cap,keys in ((shift,0.,req),(100.,.1,req),(shift,.1,np.vstack((f[i],f[i],req[2:])))):
        accepted,_=invoke(amount,cap,keys)
        assert not accepted
    assert np.array_equal(pack(p)[:1456],pack(next_p)[:1456])
    new_w=np.vstack((next_p['out'],next_p['bias']))
    change=new_w-w
    after=f@new_w
    assert logits[i].argmax()!=y[i] and after[i].argmax()==y[i]
    out=dict(accepted=True,candidates=candidates,target_index=int(i),class_id=int(y[i]),
             margin_after=float(after[i,y[i]]-np.max(np.delete(after[i],y[i]))),
             norm=float(np.linalg.norm(change)),anchor_count=len(keep),
             guard_count=len(guard),anchor_max=maxabs(after[keep]-logits[keep]),
             guard_max=maxabs(after[guard]-logits[guard]),
             rejected=['zero_guard_cap','excessive_norm','conflicting_anchor'],
             restore_bitwise=True,hidden_bitwise=True)
    assert out['anchor_max']<1.e-9 and out['guard_max']<=.1+1.e-12
    # Evaluate the accepted request only after all train-side decisions are made.
    test={k:sets[k][2][:2] for k in TASKS}
    native_summary=evaluate(native,next_p,test)
    for k in TASKS:
        x,y=test[k]
        before=arc.network(p,k,x,'arc')[0].argmax(1)
        current=arc.network(next_p,k,x,'arc')[0].argmax(1)
        out[k]=dict(correct_before=int((before==y).sum()),correct_after=int((current==y).sum()),
                    flips=int((before!=current).sum()),native_logits=native_summary[k]['logits'])
    return out
