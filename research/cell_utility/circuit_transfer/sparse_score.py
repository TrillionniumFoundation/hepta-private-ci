"""Integer scoring, conservative summaries, and selective queries for a frozen 60-action head."""
from hashlib import sha256
from math import isqrt
import struct
import numpy as np

D,K = 64,60
SCALE = 1<<28
MAX = (1<<63)-1
TRI = np.triu_indices(D)
SIZE = len(TRI[0])
OFF = np.where(TRI[0]==TRI[1],1,2).astype("i8")
REQUEST = struct.Struct("<32sQB64b")
REPLY = struct.Struct("<32sQBBq")
META = struct.Struct("<32sBBQ")
LEVELS = (0,4,8,12)
WIDTHS = (1,2,4,8,16,32,60)


def check(value):
    if not value:
        raise ValueError("outside the scoring contract")


def encode_inputs(x):
    check(x.ndim==2 and x.shape[1]==D and np.isfinite(x).all())
    z = np.rint(31*x)
    check(np.max(abs(z))<=124 and np.all(z[:,-1]==31) and np.max(abs(z-31*x))<1e-9)
    return z.astype("i8")


def weights(prior,dense):
    check(prior.shape==(D,K) and dense.shape==(D*D,K))
    a = dense.reshape(D,D,K)
    check(np.max(abs(a-a.swapaxes(0,1)))<1e-9)
    def cast(t):
        q = np.rint(t*SCALE)
        check(np.isfinite(q).all() and np.max(abs(q))<2**31)
        return q.astype("i8")
    return cast(prior),cast((a+a.swapaxes(0,1))/2)[TRI]


def integral_dot(x,y):
    # If every possible partial sum and product fits 53 bits, binary64
    # represents all of them as exact integers, regardless of BLAS order.
    bound = int(np.max(np.sum(abs(x),axis=1)))*int(abs(y).max())
    check(bound<=MAX)
    if bound<=2**53:
        return (x.astype(float)@y.astype(float)).astype("i8")
    return x@y


def features(z):
    check(z.ndim==2 and z.shape[1]==D and z.dtype==np.dtype("i8"))
    check(z.min()>=-124 and z.max()<=124 and np.all(z[:,-1]==31))
    return z[:,TRI[0]]*z[:,TRI[1]]*OFF


def scores(z,parent,w):
    g = (z*z).sum(axis=1)[:,None]
    l = int(abs(z).sum(axis=1).max())
    check(l*int(abs(parent).max())*int(g.max())+31*l*l*int(abs(w).max())<=MAX)
    base = integral_dot(z,parent)*g
    q = np.empty_like(base)
    for start in range(0,len(z),384):
        sl = slice(start,start+384)
        q[sl] = integral_dot(features(z[sl]),w)
    return base+31*q


def radius(error):
    # For each symmetric residual R, take the smaller integer upper bound
    # on the spectral norm from ||R||_inf and sqrt(||R^2||_inf).
    r = np.zeros((K,D,D),dtype="i8")
    r[:,TRI[0],TRI[1]] = error.T
    r[:,TRI[1],TRI[0]] = error.T
    bound = abs(r).sum(axis=2).max(axis=1)
    result = []
    for row,t in zip(r,bound.tolist()):
        if t*t<=MAX:
            sq = int(abs(row@row).sum(axis=1).max())
            h = isqrt(sq)
            t = min(t,h+int(h*h<sq))
        result.append(t)
    return np.array(result,dtype="i8")


def quantize(w,bits):
    check(bits in LEVELS)
    if not bits:
        return np.zeros_like(w),np.zeros(K,dtype="i8"),radius(w)
    top = 2**(bits-1)-1
    scale = np.maximum(1,(abs(w).max(axis=0)+top-1)//top)
    small = np.sign(w)*((abs(w)+scale//2)//scale)
    check(abs(small).max()<=top)
    return small,scale,radius(w-small*scale)


def interval(z,parent,quant):
    a,scale,r = quant
    approx = scores(z,parent,a*scale)
    g = (z*z).sum(axis=1)[:,None]
    check(int(abs(approx).max())+31*int(g.max())*int(r.max())<=MAX)
    gap = 31*g*r
    return approx,approx-gap,approx+gap


def admit(low,high):
    check(low.shape==high.shape and np.all(low<=high))
    # Equality stays in the candidate set, including exact ties.
    return high>=np.max(low,axis=1,keepdims=True)


def owners(k):
    check(k in WIDTHS)
    return (np.arange(K)*k)//K


def dispatch(candidates,k):
    cells = owners(k)
    edges = np.column_stack([candidates[:,cells==i].any(axis=1) for i in range(k)])
    edges[candidates.sum(axis=1)==1] = False
    return edges


def version(parent,w,coalition,generation,k):
    check(coalition in range(8) and k in WIDTHS and generation>=0)
    record = struct.pack("<BBQ",coalition,k,generation)
    return sha256(b"quadratic-score-v1\0"+record+parent.astype("<i4").tobytes()+
                  w.astype("<i4").tobytes()).digest()


def pack_index(parent,quant,bits,digest,coalition,generation):
    a,scale,r = quant
    raw = META.pack(digest,coalition,bits,generation)+parent.astype("<i4").tobytes()
    raw += r.astype("<u8").tobytes()
    if not bits:
        return raw
    raw += scale.astype("<u4").tobytes()
    values = a.reshape(-1)&((1<<bits)-1)
    stream = ((values[:,None]>>np.arange(bits))&1).astype("u1")
    return raw+np.packbits(stream.ravel(),bitorder="little").tobytes()


def unpack_index(raw,expected):
    check(len(raw)>=META.size)
    version_id,coalition,bits,generation = META.unpack_from(raw)
    check((version_id,coalition,bits,generation)==expected and bits in LEVELS)
    check(len(raw)==META.size+4*D*K+8*K+(4*K if bits else 0)+SIZE*K*bits//8)
    offset = META.size
    parent = np.frombuffer(raw,"<i4",D*K,offset).reshape(D,K).astype("i8")
    offset += D*K*4
    r = np.frombuffer(raw,"<u8",K,offset).astype("i8")
    check(np.all(r>=0) and int(r.max())<=D*2**32)
    if not bits:
        return parent,(np.zeros((SIZE,K),dtype="i8"),np.zeros(K,dtype="i8"),r)
    scale = np.frombuffer(raw,"<u4",K,offset+K*8).astype("i8")
    flat = np.frombuffer(raw,"u1",offset=offset+K*12)
    data = np.unpackbits(flat,bitorder="little").reshape(-1,bits).astype("i8")
    values = data@(1<<np.arange(bits))
    a = np.where(values>=1<<(bits-1),values-(1<<bits),values).reshape(SIZE,K)
    check(np.all(scale>0) and np.max(abs(a))<(1<<(bits-1)))
    return parent,(a,scale,r)


def accept(request,token,cell,idx,parent,w):
    check(len(request)==REQUEST.size)
    version_id,seq,owner,*row = REQUEST.unpack(request)
    check(version_id==token and owner==cell)
    x = np.array([row],dtype="i8")
    y = scores(x,parent,w)[0]
    j = int(np.argmax(y))
    return REPLY.pack(token,seq,cell,int(idx[j]),int(y[j]))


def collect(packets,token,seq,required,layout,low,high):
    wanted = set(required)
    best = None
    for packet in packets:
        check(len(packet)==REPLY.size)
        tag,k,cell,j,value = REPLY.unpack(packet)
        check(tag==token and k==seq and cell in wanted and j<K and layout[j]==cell)
        check(low[j]<=value<=high[j])
        check(value>=int(low[layout==cell].max()))
        wanted.remove(cell)
        choice = (value,-j)
        best = choice if best is None else max(best,choice)
    check(not wanted and best is not None)
    return -best[1]


def replay_wire(z,parent,w,token,low,high,k):
    candidates = admit(low,high)
    edge = dispatch(candidates,k)
    y = candidates.argmax(axis=1)
    by_cell = owners(k)
    blocks = []
    for owner in range(k):
        idx = np.flatnonzero(by_cell==owner)
        blocks.append((idx,parent[:,idx],w[:,idx]))
    record_bytes = 0
    for i in np.flatnonzero(edge.any(axis=1)):
        required = np.flatnonzero(edge[i]).tolist()
        packets = []
        for cell in required:
            raw = REQUEST.pack(token,int(i),cell,*z[i])
            packet = accept(raw,token,cell,*blocks[cell])
            record_bytes += len(raw)+len(packet)
            packets.append(packet)
        y[i] = collect(packets,token,int(i),required,by_cell,low[i],high[i])
    return y,record_bytes


def evaluate(z,reference,parent,w,token,state,level,generation=1,k=4):
    quant = quantize(w,level)
    raw = pack_index(parent,quant,level,token,state,generation)
    p,q = unpack_index(raw,(token,state,level,generation))
    check(np.array_equal(p,parent) and all(np.array_equal(a,b) for a,b in zip(q,quant)))
    approx,low,high = interval(z,p,q)
    check(np.all(low<=reference) and np.all(reference<=high))
    wanted = admit(low,high)
    certain = wanted.sum(axis=1)==1
    check(wanted[np.arange(len(z)),reference.argmax(axis=1)].all())
    # Offline reference oracle, used only after the request plan is fixed.
    result = np.where(wanted,reference,-MAX).argmax(axis=1)
    check(np.array_equal(result,reference.argmax(axis=1)))
    if level==8:
        recovered,size = replay_wire(z,p,w,token,low,high,k)
        check(np.array_equal(result,recovered))
        check(size==int(dispatch(wanted,k).sum())*(REQUEST.size+REPLY.size))
    test = slice(472,None)
    wrong = approx.argmax(axis=1)!=result
    cells = dispatch(wanted[test],k)
    n = int(cells.sum())
    trials = len(cells)
    total = n*(REQUEST.size+REPLY.size)
    return dict(level=level,index=len(raw),net=total,with_index=total+len(raw),
                local=int(certain[test].sum()),local_old=int(certain[:472].sum()),
                columns=int(wanted[test].sum()),edges=n,wire_verified=level==8,
                affected=int(wrong[test].sum()),affected_old=int(wrong[:472].sum()),
                language_changed=wrong[test].reshape(-1,10).sum(axis=0).tolist(),
                language_edges=cells.sum(axis=1).reshape(-1,10).sum(axis=0).tolist(),
                fanout=np.bincount(cells.sum(axis=1),minlength=k+1).tolist(),
                loads={str(t):dispatch(wanted[test],t).sum(axis=0).tolist() for t in WIDTHS},
                levels_ok=2*n<=trials*k)


def label_report(score,truth):
    ok = score==truth
    return ok.reshape(-1,10).sum(axis=0).tolist()
