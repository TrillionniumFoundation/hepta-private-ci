"""Exhaustive finite audit of a programmable HCSN head."""
from bank import *
from bound import certificate,geometry

def summary(y,T):
    return dict(correct=int((y*T>0).sum()),total=T.size,
                margin=float((y*T).min()),error=float(abs(y-T).max()))
def driver_batch(fs,heads):
    U,Q,scale=fs
    gate=np.tile(Q,(1,len(U)))
    W=heads.reshape(len(heads),-1)
    for row in U:
        yield ((gate*np.repeat(row,M))@W.T)*scale

def flips(T,Fs,A,V,mode):
    """One arbitrary exception from the base per head, score against all addresses."""
    n=len(T)
    base=assign(A,T,V)
    stats=dict(trials=0,decisions=0,missed=0,collateral=0,min_changed=T.size,max_changed=0,
               max_error=0.,min_margin=100.,weights_changed_total=0)
    for row in range(n):
        targets=np.tile(T[None,:,:],(M,1,1))
        ids=np.arange(M)
        targets[ids,row,ids]*=-1
        if mode=='local':
            heads=np.tile(base[None,:,:],(M,1,1))
            for j in ids:transaction(heads[j],A,targets[j,:,j],j)
        else:
            heads=((A@targets)@V.T).astype('f4')
        changed=np.sum(heads.view('u4')!=base.view('u4'),axis=(1,2))
        stats['min_changed']=min(stats['min_changed'],int(changed.min()))
        stats['max_changed']=max(stats['max_changed'],int(changed.max()))
        stats['weights_changed_total']+=int(changed.sum())
        for src,scores in enumerate(driver_batch(Fs,heads)):
            target=targets[:,src,:].T
            product=scores*target
            bad=product<=0
            miss=int(np.trace(bad)) if src==row else 0
            stats['missed']+=miss
            stats['collateral']+=int(bad.sum())-miss
            stats['max_error']=max(stats['max_error'],float(abs(scores-target).max()))
            stats['min_margin']=min(stats['min_margin'],float(product.min()))
            stats['decisions']+=product.size
        stats['trials']+=M
    assert stats['trials']==T.size and stats['decisions']==T.size**2
    return stats

def walk(T,fs,A,V):
    # Transaction state is saved before each change. A separate authoritative sign table
    # supplies each revised column. Inference never sees that table.
    base=assign(A,T,V)
    w=base.copy()
    receipts=[]
    target=T.copy()
    wrong=0
    checked=0
    margin=5.
    n=len(T)
    U,Q,s=fs
    # Each publication below is evaluated by the separable linear formula.
    for j in range(M):
        for i in range(n):
            target[i,j]*=-1
            receipts.append(transaction(w,A,target[:,j],j))
            product=compact(fs,w)*target
            wrong+=int((product<=0).sum())
            margin=min(margin,float(product.min()))
            checked+=product.size
    final=summary(physical_score(fs,w),-T)
    assert np.array_equal(target,-T)
    for old in reversed(receipts):revert(w,old)
    assert w.tobytes()==base.tobytes()
    return dict(patches=len(receipts),decisions=checked,wrong=wrong,min_margin=margin,
                final=final,reverted=True,receipt_payload_f32_bytes=4*n*len(receipts))
def direct(T):
    n=len(T)
    ix=np.arange(T.size)
    payload=np.packbits(T.ravel()>0,bitorder='little')
    recovered=(((payload[ix//8]>>(ix%8))&1)*2.-1).reshape(T.shape)
    additive=T.mean(axis=1,keepdims=True)+T.mean(axis=0)-T.mean()
    source_major=np.broadcast_to(np.where(T.mean(1,keepdims=True)>=0,1.,-1.),T.shape)
    query_major=np.broadcast_to(np.where(T.mean(0)>=0,1.,-1.),T.shape)
    return dict(bit_table=summary(recovered,T),packed_bytes=len(payload),
      closed_form=summary(signs(n),T),source_only=summary(source_major,T),
      query_only=summary(query_major,T),additive=summary(np.where(additive>=0,1.,-1.),T))

def ablations(d,L,n,fs,T,W):
    B,Q,s=fs
    report={}
    for name,args in [('reset',dict(reset=True)),('other_dt',dict(dt=.90)),
                      ('one_blank',dict(gap=1)),('eight_blanks',dict(gap=8))]:
        report[name]=summary(physical_score(factors(d,L,n,**args),W),T)
    report['gate_off']=summary(physical_score((B,np.full_like(Q,.5),s),W),T)
    report['wrong_wiring']=summary(physical_score(fs,np.roll(W,1,axis=0)),T)
    report['uncompensated']=summary(physical_score(fs,T.astype('f4')),T)
    small=W.copy()
    small[1::2,:]=0
    report['half']=summary(physical_score(fs,small),T)
    score=physical_score(fs,W)
    report['ablate_one_intended_scalar']={}
    for i,j in [(0,0),(n-1,127)]:
        h=W.copy()
        h[i,j]=0
        z=physical_score(fs,h)
        report['ablate_one_intended_scalar'][str((i,j))]=dict(flips=int((z*T<=0).sum()),
                                      changed_logits=int((score!=z).sum()),peak=float(abs(z-score).max()))
    return report
def one(d,L,n,full_audit):
    fs=factors(d,L,n)
    ref=factors(d,L,n,np.float64)
    B,Q,s=fs
    a,b=restrict(B)
    row_eigs=[a-b,a+(n-1)*b]
    h=np.linalg.svd(Q.astype(float),compute_uv=False)
    assert h.min()>0
    r=dict(d=d,layers=L,n=n,effective=n*M,profile_input=32,
      B_diag=a,B_offdiag=b,source_eigen=row_eigs,
      singular_min=float(min(map(abs,row_eigs))*h.min()*s),
      singular_max=float(max(map(abs,row_eigs))*h.max()*s),
      source_f64_error=float(abs(B-ref[0]).max()),
      query_f64_error=float(abs(Q-ref[1]).max()),branches={})
    T=signs(n)
    noise=signs(n,True)
    assert np.array_equal(T@T.T,np.eye(n)*M)
    r['direct']=direct(T)
    r['direct_noise']=direct(noise)
    r['immutable_prior_additive_misses_at_least']=T.size//8
    r['native_lower_bound_bits']=T.size
    for mode in ['full','local']:
        A,V=compiler(d,L,n,mode)
        W=assign(A,T,V)
        y=physical_score(fs,W)
        exact=physical_score(ref,(A@T)@V.T)
        C=certificate(fs,A,V,mode)
        nz=assign(A,noise,V)
        obj=dict(regular=summary(y,T),programmed_real=summary(exact,T),
             irregular=summary(physical_score(fs,nz),noise),bound=C,
             max_compact_diff=float(abs(compact(fs,W)-y).max()),
             layout=count_layout(d,L,n,W),fingerprint=sha(W.tobytes()))
        assert obj['regular']['error']<=C['uniform_score_error']
        assert obj['irregular']['error']<=C['uniform_score_error']
        if full_audit:
            obj['all_flips']=flips(T,fs,A,V,mode)
            assert obj['all_flips']['max_error']<C['uniform_score_error']
            if mode=='local':
                obj['walk']=walk(T,fs,A,V)
                assert not obj['walk']['wrong']
        else:obj['all_flips']='see native 8-source audit and all-table certificate'
        if mode=='full':obj['ablations']=ablations(d,L,n,fs,T,W)
        x,q=events(n)
        for i,j in [(0,0),(0,127),(n-1,11),(n-1,127)]:
            assert request(d,L,n,W,x[i],q[j])*T[i,j]>0
        try:request(d,L,n,W,np.zeros(32),q[0])
        except ValueError:pass
        else:raise AssertionError()
        r['branches'][mode]=obj
    return r
def run():
    out=dict(lock=sha((HERE/'LOCK.json').read_bytes()),geometry=geometry(),native={},matched={})
    for (d,L,total),n in zip(CFG['tiers'],CFG['source_count']):
        key=str(d)
        out['native'][key]=one(d,L,n,True)
        out['native'][key]['reference_full_parameter_count']=total
        out['matched'][key]=one(d,L,8,False) if n!=8 else 'native'
    return out
if __name__=='__main__':
    with open(sys.argv[1],'x') as f:json.dump(run(),f,sort_keys=True,indent=1)
