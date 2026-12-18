"""A finite alphabet in a fixed 140-coordinate subspace. Nothing beyond the payload is fitted."""
from pathlib import Path
import sys,json,hashlib,math
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'dual').is_dir() else (D.parent/'r20').resolve()
sys.path.insert(0,str(R/'dual'))
from packed import corpus,greedy,decide,rate,np,LAM,UNIT
if not __debug__:raise RuntimeError('assertions required')
WIDTH=14
LIMIT=140*WIDTH
DEN=2**14
BITS=513*3+8*3*16
POSITIONS=513*3
# Use a fixed 16-bit method tag. All variable positions and centers are serialized.
K=max(k for k in range(2*POSITIONS//3+1) if (math.comb(POSITIONS,k)<<k)<=2**(LIMIT-16))

def training(tau):
    x,y,s,q,t,ids=corpus(tau)
    keeps=np.arange(len(x))
    counts=[]
    while True:
        a=x[keeps]
        b=y[keeps]
        counts.append(len(a))
        index=greedy(a.T@a,a.T@b)
        extent={row.tobytes() for row in q[:,index]}
        ok=[row.tobytes() not in extent for row in a[:,index]]
        if all(ok):break
        keeps=keeps[np.array(ok)]
    assert counts==[191,150,136,124,120,119,115]
    assert not {r.tobytes() for r in a} & {r.tobytes() for r in q}
    return a,b,q,t,ids,index

def moments(a,b):
    return a.T@a+LAM*np.eye(a.shape[1]),a.T@b

def solve(a,b):
    return np.linalg.solve(*moments(a,b))

def round_q14(w):
    z=np.rint(w*DEN).astype(np.int64)
    assert np.abs(z).max()<32768
    return z

def encode_idx(ids,v):
    assert len(ids)==513 and v.shape==(8,3)
    bits=0
    for z in ids:
        assert 0<=z<8
        bits=bits*8+int(z)
    for z in v.ravel():
        assert -32768<=z<32768
        bits=(bits<<16)|(int(z)&65535)
    return bits

def decode_idx(bits):
    words=[]
    for _ in range(24):
        z=bits&65535
        words.append(z-65536 if z>=32768 else z)
        bits>>=16
    v=np.array(words[::-1],dtype=np.int64).reshape(8,3)
    ids=[]
    for _ in range(513):
        ids.append(bits&7)
        bits>>=3
    assert not bits
    return v[ids[::-1]]

def encode_sparse(w):
    # Combinatorial number system plus ordered signs.
    nz=np.flatnonzero(w.ravel())
    assert len(nz)==K
    ranks=sum(math.comb(int(i),j+1) for j,i in enumerate(nz))
    signs=sum(int(w.ravel()[i]>0)<<j for j,i in enumerate(nz))
    return ranks<<K|signs

def decode_sparse(data):
    signs=data&((1<<K)-1)
    rank=data>>K
    assert 0<=rank<math.comb(POSITIONS,K)
    out=np.zeros(POSITIONS,dtype=np.int64)
    i=POSITIONS-1
    for j in range(K,0,-1):
        while math.comb(i,j)>rank:i-=1
        rank-=math.comb(i,j)
        out[i]=2*((signs>>(j-1))&1)-1
        i-=1
    assert rank==0
    return out.reshape(513,3)

def tag(k,bits):
    assert 1<=k<=4 and 0<=bits<2**(LIMIT-16)
    return (bits<<16)|k

def decode(payload):
    assert 0<=payload<2**LIMIT
    k=payload&65535
    data=payload>>16
    if k==1:
        assert data<2**POSITIONS
        return np.array([2*((data>>i)&1)-1 for i in range(POSITIONS)]).reshape(513,3)
    if k==2:return decode_sparse(data)
    if k in (3,4):return decode_idx(data)
    raise ValueError('unrecognized encoding')

def bitcost(tag_id):
    return 16+[POSITIONS,(math.comb(POSITIONS,K)*(1<<K)-1).bit_length(),BITS,BITS][tag_id-1]

def kmeans(w):
    centers=[np.zeros(3)]
    for _ in range(7):
        d=((w[:,None,:]-np.array(centers)[None,:,:])**2).sum(2)
        centers.append(w[d.min(1).argmax()])
    centers=np.array(centers)
    for _ in range(128):
        q=((w[:,None,:]-centers[None,:,:])**2).sum(2).argmin(1)
        z=np.stack([w[q==i].mean(0) if (q==i).any() else centers[i] for i in range(8)])
        if np.array_equal(z,centers):break
        centers=z
    return q,centers

def optim(a,b,ids):
    """Alternation on true training loss. Always decode with the quantized codebook."""
    x,y=moments(a,b)
    ids=ids.copy()
    order=np.arange(len(ids))
    history=[]
    for step in range(128):
        p=np.eye(8)[ids]
        assert np.all(p.sum(0)>0)
        z=np.linalg.solve(p.T@x@p,p.T@y)
        w=z[ids].copy()
        f=float(np.sum((a@w-b)**2)+LAM*np.sum(w*w))
        assert not history or f<=history[-1]+1e-8
        history.append(f)
        grad=x@w-y
        pops=np.bincount(ids,minlength=8)
        moves=0
        for j in order:
            if pops[ids[j]]<=1:continue
            shifts=z-w[j]
            costs=2*(shifts@grad[j])+x[j,j]*(shifts**2).sum(1)
            k=costs.argmin()
            if costs[k]>=-1e-10:continue
            grad+=np.outer(x[:,j],shifts[k])
            pops[ids[j]]-=1
            pops[k]+=1
            ids[j]=k
            w[j]=z[k]
            moves+=1
        if not moves:break
    assert not moves
    return ids,z,history

def fit(a,b):
    w=solve(a,b)
    # Zero maps to -1 in the sign-only baseline.
    sign=tag(1,sum(int(x>0)<<i for i,x in enumerate(w.ravel())))
    keep=np.argsort(-np.abs(w).ravel(),kind='stable')[:K]
    sparse=np.zeros(w.size,int)
    sparse[keep]=2*(w.ravel()[keep]>0)-1
    tri=tag(2,encode_sparse(sparse))
    assert np.array_equal(decode(tri).ravel(),sparse)
    ids,centers=kmeans(w)
    km=tag(3,encode_idx(ids,round_q14(centers)))
    assert np.array_equal(decode(km),round_q14(centers)[ids])
    labels,z,history=optim(a,b,ids)
    improved=tag(4,encode_idx(labels,round_q14(z)))
    assert np.array_equal(decode(improved),round_q14(z)[labels])
    return dict(sign=sign,sparse=tri,euclidean=km,task=improved),history

def panel(a,b,q,t,ids,index,bank):
    full=np.rint(solve(a,b)*UNIT).astype(np.int64)
    targets=decide(q@full)
    rows={}
    def measure(name,w,x,xt):
        pred=decide(xt@w)
        rows[name]=dict(train=int(sum(decide(x@w)==decide(b))),changed=int(sum(pred!=targets)),
             **rate(pred,t,ids))
    measure('full',full,a,q)
    short=np.rint(solve(a[:,index],b)*UNIT).astype(np.int64)
    measure('selected',short,a[:,index],q[:,index])
    for k,payload in bank.items():
        w=decode(payload)
        measure(k,w,a,q)
        rows[k].update(bits=bitcost(payload&65535),entries=int(np.count_nonzero(w)),
                       sha=hashlib.sha256(w.astype('<i8').tobytes()).hexdigest())
    return rows

def run(tau):
    a,b,q,t,ids,index=training(tau)
    bank,h=fit(a,b)
    results=panel(a,b,q,t,ids,index,bank)
    assert results['full']['original']['clean']==154 and results['selected']['original']['clean']==160
    return dict(results=results,loss=h,k=K,training=len(a),testing=len(q),limit=LIMIT,
                next_sparse=16+(math.comb(POSITIONS,K+1)*2**(K+1)-1).bit_length())

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
