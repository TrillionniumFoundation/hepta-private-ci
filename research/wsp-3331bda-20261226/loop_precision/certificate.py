"""Integer geometry, exhaustive factored local truth tables and synchronous trace."""
from execution import (Runner,roundto,DEFAULT,GOALS,I,R,C,SCALE,OFFSETS,SYMBOLS,Path,sys,
                       digest,HERE,np,json,csv_rows)
from itertools import product


def geometry(model):
    w=model.w
    gamma=512 if model.dtype=='bf16' else 64
    x,y=R-14,C-14
    u=model.init+w['emb.char'][0]
    assert np.array_equal(u[:,3],x*x+y*y-224)
    q=roundto(u@w['L0.Wq'],model.dtype)
    k=roundto(u@w['L0.Wk'],model.dtype)
    maximum=0.
    row_min=np.inf
    row_max=-np.inf
    errors=set()
    peak_errors=0
    for i,(dr,dc) in enumerate(OFFSETS):
        b=slice(i*8,i*8+8)
        query=q[:,b]
        keys=k[:,b]
        expected=np.column_stack((x,y,x*x+y*y-224,np.ones(900)))
        assert np.array_equal(keys[:,:4],expected) and not keys[:,4:].any()
        exact=np.column_stack((2*(x+dr),2*(y+dc),-np.ones(900)))
        assert np.array_equal(query[:,:3]/gamma,exact) and not query[:,4:].any()
        r=(x+dr)**2+(y+dc)**2
        offset=query[:,3]/gamma+r+223
        assert (offset==np.round(offset)).all()
        errors.update(map(int,offset))
        peak_errors+=int(np.count_nonzero(offset))
        sq=(x[:,None]+dr-x[None,:])**2+(y[:,None]+dc-y[None,:])**2
        dots=query@keys.T
        assert np.array_equal(dots/gamma,1-sq+offset[:,None])
        maximum=max(maximum,float(np.max(abs(dots))))
        low=roundto(dots/SCALE,model.dtype)
        assert np.isfinite(low).all()
        row_min=min(row_min,float(low.min()))
        row_max=max(row_max,float(low.max()))
        a=model.attention[i]
        assert a.nnz==900 and np.array_equal(a.indices,GOALS[i]) and np.all(a.data==1.)
        assert np.array_equal(a.indptr,np.arange(901))
    return dict(key_query_pairs=4*900**2,raw_max_abs=maximum,low_score_min=row_min,
                low_score_max=row_max,common_offsets=sorted(errors),nonzero_offsets=peak_errors)


def closure(w):
    assert np.max(abs(w['L0.W1']))<=8 and np.max(abs(w['L0.W2']))<=1
    assert np.all(w['L0.W1']==w['L0.W1'].astype(int))
    assert np.all(w['L0.W2']==w['L0.W2'].astype(int))
    assert np.all(w['L0.b1']*2==(w['L0.b1']*2).astype(int))
    assert np.max(abs(w['L0.b1']))<=3.5
    assert np.max(abs(w['L0.W1']).sum(axis=0))<=64
    assert not w['L0.W2'][:,:7].any() and not w['L0.b2'].any()
    support=(w['L0.W1']!=0).astype(int)@(w['L0.W2']!=0).astype(int)
    phase={4,*range(7,14),*(15+5*i+j for i in range(4) for j in range(3))}
    path={14,*(15+5*i+j for i in range(4) for j in (3,4))}
    for j in range(7,35):
        allowed=phase if j<14 else path if j==14 else {j}
        assert set(np.flatnonzero(support[:,j]))<=allowed
    check_v=np.zeros((35,32))
    check_o=np.zeros((32,35))
    for i in range(4):
        for j,source in enumerate((7,8,9,14,13-i)):
            check_v[source,8*i+j]=1
            check_o[8*i+j,15+5*i+j]=1
    assert np.array_equal(w['L0.Wv'],check_v) and np.array_equal(w['L0.Wo'],check_o)
    symbols=np.zeros((4,35))
    symbols[:,0]=1
    symbols[0,4]=1
    symbols[2,[5,14]]=1
    symbols[3,[6,7]]=1
    assert np.array_equal(symbols,w['emb.char'][:4])
    for name in ('emb.row','emb.col'):
        assert not w[name][:30,4:].any() and not w[name][:30,0].any()
    for i in range(4):
        for marked in (0,1):
            if i==0 and marked:
                continue
            state=symbols[i].copy()
            state[14]=marked
            logits=state@w['out.W']+w['out.b']
            expected=4 if i==1 and marked else i
            assert np.argmax(logits)==expected
    assert not w['out.W'][[1,2,3,7,8,9,10,11,12,13,*range(15,35)]].any()


def feed(u,m):
    w=m.w
    pre=u@w['L0.W1']+w['L0.b1']
    assert np.array_equal(roundto(pre,m.dtype),pre)
    relu=np.maximum(pre,0.)
    update=relu@w['L0.W2']+w['L0.b2']
    assert np.array_equal(roundto(update,m.dtype),update)
    out=u+update
    assert np.array_equal(roundto(out,m.dtype),out)
    assert not out[:,15:].any()
    return out


def local(m):
    closure(m.w)
    # State 3 encodes an undiscovered vertex. Direction 4 encodes no arrow.
    sets=np.asarray(list(product(range(2),range(4),range(5),*[range(4)]*4)))
    n=len(sets)
    u=np.zeros((n,35),dtype=np.float32)
    wall,own,old=sets[:,:3].T
    near=sets[:,3:]
    u[:,4]=wall
    u[:,7:10]=own[:,None]==np.arange(3)
    u[:,10:14]=old[:,None]==np.arange(4)
    for k in range(4):
        u[:,15+5*k:18+5*k]=near[:,k,None]==np.arange(3)
    out=feed(u,m)
    for i in range(3):
        new=(wall==0)&(own==3)&(near==(i-1)%3).any(1)
        assert np.array_equal(out[:,7+i],(own==i)|new)
    choices=(own[:,None]!=3)&(near==(own[:,None]-1)%3)
    first=choices&(np.cumsum(choices,axis=1)==1)
    assert np.array_equal(out[:,10:14],first)
    # Distinct neighboring combinations are independent in the path subgraph.
    bits=np.asarray(list(product(range(2),repeat=9)))
    v=np.zeros((len(bits),35),dtype=np.float32)
    v[:,14]=bits[:,0]
    v[:,18:35:5]=bits[:,1:5]
    v[:,19:35:5]=bits[:,5:]
    marked=bits[:,0]
    count=(bits[:,1:5]*bits[:,5:]).sum(1)
    assert np.array_equal(feed(v,m)[:,14],marked+(1-marked)*count)
    return dict(phase_and_direction=n,path_cases=len(bits))


def symbolic(h,nxt,i):
    """No network weights in the expected update. Inputs are the previous state."""
    assert np.array_equal(h[:,:7],nxt[:,:7])
    assert not nxt[:,15:].any()
    bits=h[:,4:15]
    assert ((bits==0)|(bits==1)).all()
    phase=h[:,7:10].astype(bool)
    direction=h[:,10:14].astype(bool)
    marked=h[:,14].astype(bool)
    assert (phase.sum(1)<=1).all() and (direction.sum(1)<=1).all()
    adj=np.roll(phase[GOALS],1,axis=2)
    new_phase=phase|((~h[:,4].astype(bool)&~phase.any(1))[:,None]&adj.any(0))
    assert np.array_equal(new_phase,nxt[:,7:10])
    matched=(adj&phase[None,:,:]).any(2).T
    new_direction=matched&(matched.cumsum(1)==1)
    assert np.array_equal(new_direction,nxt[:,10:14])
    reaching=np.stack([direction[idx,3-j]&marked[idx] for j,idx in enumerate(GOALS)])
    assert (reaching.sum(0)[~marked]<=1).all()
    assert np.array_equal(marked|reaching.any(0),nxt[:,14])


def run(root):
    q,label=csv_rows(root,'train')[0]
    modes={}
    for k in ('b_gauge','h_gauge'):
        m=Runner(root,k)
        geo=geometry(m)
        logic=local(m)
        ans,t,status=m.solve(q,symbolic)
        assert status=='ok' and ans==label
        modes[k]=dict(geometry=geo,logic=logic,synchronous_steps=t,output_sha256=digest(ans.encode()))
    return dict(modes=modes,source=digest((HERE/'certificate.py').read_bytes()),
                executor=digest((HERE/'execution.py').read_bytes()))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else DEFAULT),
                     sort_keys=True,indent=2,allow_nan=False))
