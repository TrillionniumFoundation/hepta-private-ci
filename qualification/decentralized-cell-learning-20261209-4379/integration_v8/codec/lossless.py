"""A column quotient for integer moments, exact relative to V8. No feature rows transmitted."""
from counts import *
from federated import vec,worker,decode as decode_v8
def unvec(a,n,k):
    G=np.zeros((n,n),dtype=np.int64)
    i,j=np.triu_indices(n)
    G[i,j]=a[:len(i)];G[j,i]=G[i,j]
    return G,a[len(i):].reshape(n,k)
def groups(G,H):
    # Two columns belong to one class exactly when their joint integer rows coincide up to sign.
    B=np.column_stack([G,H])
    labels=np.zeros(len(G),dtype='<i2')
    ids=[];seen={}
    for i,u in enumerate(B):
        k=int(np.argmax(u!=0))
        if u[k]==0:continue
        s=1 if u[k]>0 else -1
        key=(u[k:]*s).tobytes(),k
        pos=seen.get(key)
        if pos is None:
            ids.append(i);pos=len(ids)*s;seen[key]=pos
        labels[i]=s*pos
    return labels,np.array(ids,dtype=int)
def pack(G,H):
    labels,ids=groups(G,H)
    m=len(ids)
    v=vec(G[np.ix_(ids,ids)],H[ids])
    # Build a dictionary of magnitudes. Sign runs and zero runs share a small alphabet.
    mag,ix=np.unique(abs(v),return_inverse=True)
    assert len(mag)<2**31
    rank=np.sign(v)*(ix+1)
    rank[v==0]=0
    bs=2 if len(mag)<32768 else 4
    code=rank.astype('<i'+str(bs))
    gaps=np.diff(np.r_[np.int64(0),mag]).astype('<i8')
    parts=[labels.tobytes(),gaps.view('u1').reshape(-1,8).T.tobytes(),code.view('u1').reshape(-1,bs).T.tobytes()]
    payload=struct.pack('<HBI',m,bs,len(mag))+zlib.compress(b''.join(parts),9)
    return payload,m,len(mag)
def unpack(pkt,n,k):
    m,bs,levels=struct.unpack_from('<HBI',pkt)
    assert m<=n and bs in (2,4)
    sz=m*(m+1)//2+m*k
    raw=zlib.decompress(pkt[7:])
    assert len(raw)==n*2+levels*8+sz*bs
    labels=np.frombuffer(raw,dtype='<i2',count=n)
    def unshuffle(b,w):return np.frombuffer(b,'u1').reshape(w,-1).T.copy().view('<i'+str(w)).ravel()
    gap=unshuffle(raw[2*n:2*n+8*levels],8)
    mag=np.r_[np.int64(0),gap.cumsum()]
    ix=unshuffle(raw[2*n+8*levels:],bs)
    v=mag[abs(ix)]*np.sign(ix)
    P,Q=unvec(v,m,k)
    P=np.pad(P,((1,0),(1,0)));Q=np.pad(Q,((1,0),(0,0)))
    s=np.sign(labels);j=abs(labels)
    return vec(P[np.ix_(j,j)]*s[:,None]*s[None,:],Q[j]*s[:,None])
def compress(b):
    X,Y,w,_=b;n=X.shape[1];k=Y.shape[1]
    src,raw,num,_=worker(b)
    a=decode_v8(src,n*(n+1)//2+n*k)
    G,H=unvec(a,n,k)
    packet,r,u=pack(G,H)
    restored=unpack(packet,n,k)
    assert restored.dtype==np.int64 and np.array_equal(a,restored)
    return packet,dict(reference_bytes=len(src),row_bytes=raw,signed_classes=r,levels=u,
        payload_bytes=len(packet),rows=num,verified_coefficients=len(a))
def run():
    base=json.loads((D/'federated.json').read_text())
    test,_=dataset('dev')
    out={}
    with ProcessPoolExecutor(4,mp_context=get_context('fork'))as pool:
        for dm,d in test.items():
            ids=d.train()
            jobs=[pool.submit(compress,(*d.batch(np.array([i for i in ids if d.keys[i][0]==p])),30))for p in d.full]
            rows=[];agg=None
            for job in jobs:
                msg,z=job.result()
                rows.append(z)
                v=unpack(msg,768,len(d.acts))
                agg=v.copy() if agg is None else agg+v
            h=sha(agg.astype('<i8').tobytes());assert h==base[dm]['agg_sha']
            sums={k:sum(x[k]for x in rows)for k in rows[0]}
            assert sums['reference_bytes']==base[dm]['compressed_statistics_bytes']
            print(dm,sums,flush=True)
            out[dm]=dict(aggregate=h,by_profile=rows,totals=sums)
    (HERE/'lossless.json').write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
if __name__=='__main__':run()
