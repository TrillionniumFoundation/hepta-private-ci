"""Single-host peer transport, deterministic fixed point merges, and conservative prediction stability."""
from smallio import *
import zlib, struct, threading, gc, ctypes
from concurrent.futures import ThreadPoolExecutor
from scipy.sparse import csr_matrix

def vec(G,H):
    i,j=np.triu_indices(len(G))
    return np.r_[G[i,j],H.ravel()]

def unpack(z,d,m):
    i,j=np.triu_indices(d)
    G=np.zeros((d,d))
    G[i,j]=z[:len(i)]
    G[j,i]=G[i,j]
    return G,z[len(i):].reshape(d,m)
def packet(x):
    # Two fixed-length streams plus count. A caller supplies epoch, shapes and sender.
    nz=np.flatnonzero(x)
    raw=struct.pack('<I',len(nz))+nz.astype('<u4').tobytes()+x[nz].astype('<i8').tobytes()
    return zlib.compress(raw,6)
def decode(a,n):
    y=zlib.decompress(a);k=struct.unpack_from('<I',y)[0]
    assert len(y)==4+12*k
    i=np.frombuffer(y,'<u4',count=k,offset=4)
    assert k<=n and np.all(i<n) and np.all(i[1:]>i[:-1])
    v=np.zeros(n,dtype=np.int64)
    v[i]=np.frombuffer(y,'<i8',offset=4+4*k)
    return v
def worker(batch):
    X,Y,w,P=batch
    G,H=mass(X,Y,w)
    z=vec(G,H)
    assert abs(w.sum()-100)<1e-9 and max(abs(z))*2**P < 2**61
    q=np.rint(z*2**P).astype(np.int64)
    row=zlib.compress(b''.join([X.indptr.astype('<u4').tobytes(),X.indices.astype('<u2').tobytes(),
        X.data.astype('<f8').tobytes(),Y.argmax(1).astype('u1').tobytes(), w.astype('<f8').tobytes()]),6)
    return packet(q),len(row),len(w),threading.get_ident()
def go(d,ridge,pool,P=30):
    ids=d.train()
    single=d.batch(ids)
    X,Y,w=single
    dsize=X.shape[1]
    j,U,score=d.judge('test')
    m=Y.shape[1];n=dsize*(dsize+1)//2 + m*dsize
    groups=[[i for i in ids if d.keys[i][0]==p] for p in d.full]
    assert sorted(sum(groups,[]))==list(ids)
    for ix in groups:assert {d.keys[i][1] for i in ix}=={'g','s'}
    jobs=[pool.submit(worker,(*d.batch(np.array(ix)),P)) for ix in groups]
    packets=[job.result() for job in jobs]
    gc.collect();ctypes.CDLL(None).malloc_trim(0)
    agg=np.zeros(n,dtype=np.int64)
    # Compute the integer overflow upper bound in Python, before each addition.
    b=0
    for a,_,_,_ in packets:
        u=decode(a,n)
        b+=int(np.max(np.abs(u)))
        assert b<2**63
        agg+=u
    shuffled=np.random.default_rng(4379).permutation(len(packets))
    ag2=np.zeros(n,dtype=np.int64)
    for k in shuffled:ag2+=decode(packets[k][0],n)
    assert np.array_equal(agg,ag2)
    del ag2
    G,H=mass(X,Y,w);W=direct(G,H,ridge)
    logits=U@W
    F,T=unpack(agg/2**P,len(G),m)
    R=direct(F,T,ridge)
    same=(logits.argmax(1)==(U@R).argmax(1))
    # In exact arithmetic, relative to the sum of the stored floating matrices.
    # Reference is their same-order double-precision centralized fit. Check its discrepancy as well.
    e=len(packets)*2.**(-P-1)
    g=len(G)*e;h=math.sqrt(G.size*m/len(G))*e
    assert g<ridge
    delta=(h+g*la.norm(W))/(ridge-g)
    gap=np.sort(logits)[:,-1]-np.sort(logits)[:,-2]
    rad=math.sqrt(2.)*np.sqrt(U.multiply(U).sum(1).A.ravel())*delta
    return dict(profiles=len(groups),trials=len({d.keys[i]for i in ids}),rows=len(w),linux_threads=len({x[3] for x in packets}),
        local_sum_max_abs_bound=b,P=P,vector_len=n,compressed_statistics_bytes=sum(x[0].__len__()for x in packets),
        compressed_csr_row_bytes=sum(x[1]for x in packets),dense_packed_bytes=n*8*len(groups),
        compressed_broadcast_head_bytes=len(zlib.compress(np.rint(R*2**24).astype('<i8').tobytes(),6)),
        agg_sha=sha(agg.astype('<i8').tobytes()),permutation_agrees=True,
        max_gram_error=float(abs(F-G).max()),max_rhs_error=float(abs(H-T).max()),
        norm_diff=float(la.norm(W-R)),analytical_rounding_bound=delta,gram_max_scalar_rounding=e,
        stable_margin_bound=int(sum(gap>rad)),predictions=len(j),flips=int((~same).sum()),
        q24_coefficient_diffs=int((np.rint(W*2**24)!=np.rint(R*2**24)).sum()))
if __name__=='__main__':
    dataset0,_=dataset('test')
    gc.collect();ctypes.CDLL(None).malloc_trim(0)
    selected=json.loads((D/'dev.json').read_text())['selection']
    with ThreadPoolExecutor(8) as pool:
        res={dm:go(d,selected[dm]['gs'],pool) for dm,d in dataset0.items()}
    print(res)
    (D/'federated.json').write_text(json.dumps(res,indent=1,sort_keys=True)+'\n')
