"""Sparse feedback addresses with a fixed base-route pass, written into real output rows."""
from slot_feedback import *
FEED='3f4b9ace1a64b6b556dcc667610eb0f385e3dc7a5fe4e2eaa7a51477b94185f3'
ARMS2=(1,6,8)
def allocate(feedback):
    ledger=pinned(feedback/'slot_feedback.json',FEED)
    active=[i for i,v in enumerate(ledger['field'])if v]
    need(len(active)==31 and 0 not in active,'field')
    support=Counter({int(i):v for i,v in ledger['support'].items()})
    index={key:j for j,key in enumerate(active,217)}
    return index,ledger['field'],support
def design(before,index,field,support,m):
    after=before.copy()
    for k,j in index.items():
        if support[k]>=m:after[j,DIRECTIONS[k]]=field[k]
    return after
def apply(A,groups,index):
    bit=A.copy()
    need(not bit[:,217:].any(),'protected')
    lookup=np.full(513,-1,'i4')
    for k,j in index.items():lookup[k]=j
    col=lookup[groups]
    row=np.flatnonzero(col>=0)
    bit[row,col[row]]=1
    return bit
def write(d,source_dir,pred,banks,storage,feedback):
    index,field,support=allocate(feedback)
    inputs,C,P,spans,mask=panel(source_dir,pred,storage)
    groups,req,caps,old,t=offer(inputs,P,spans)
    A=apply(inputs,groups,index)
    raw=pinned(storage/'mass_store.json',LOCK)
    params={};meta={}
    for size in SIZES:
        base=raw['models'][size]
        fn=storage/base['file']
        need(sha(fn.read_bytes())==base['sha256'],'parent')
        with np.load(fn,allow_pickle=False)as f:
            W=f['selected']
        params['restore_'+size]=W[ROWS]
        signature=digest(W)
        H,_=source(banks,size,Extension().M)
        Q,R=np.linalg.qr(H.astype(float).T,mode='reduced')
        need(np.array_equal(codes(H,W),C)and np.min(abs(np.diag(R)))>1,'basis')
        arms={}
        for m in ARMS2:
            child=design(C,index,field,support,m)
            delta=(child-C).astype(float)[:,ROWS]/16
            new=(W[ROWS].astype(float)+(Q@np.linalg.solve(R.T,delta)).T).astype('<f4')
            movement=new.astype(float)-W[ROWS].astype(float)
            err=abs(H@movement.T-delta)
            W[ROWS]=new
            params['m%d_'%m+size]=new
            readout=codes(H,W)
            need(np.array_equal(readout,child) and err.max()<1e-5,'projection')
            v=guarded(field,support,m)[groups]
            truth=np.where(req<=v,t,old)
            routed=np.argmax(A@readout.astype('i4'),1)
            need(np.array_equal(routed,truth),'semantics')
            arms[str(m)]=dict(matrix=digest(W),codes=digest(child),nonzero=int(np.count_nonzero(delta)),
                changed=int(np.count_nonzero(movement)),norm=float(np.linalg.norm(movement)),
                max_error=float(err.max()),same_error=float(err[delta==0].max()),
                replay_sha=sha(routed.astype('u1').tobytes()))
            W[ROWS]=params['restore_'+size]
            need(digest(W)==signature,'rollback')
        meta[size]=dict(prior=signature,arms=arms)
    path=d/'feedback_heads.npz'
    with path.open('xb')as f:np.savez_compressed(f,**params)
    with np.load(path,allow_pickle=False)as f:
        need(set(f.files)==set(params) and all(np.array_equal(f[k],v)for k,v in params.items()),'read')
    save(d,'slot_child.json',dict(ledger=FEED,source=SEAL,sha256=sha(path.read_bytes()),address=index,
        params=meta,size=path.stat().st_size))
