"""Short exact account messages for direct readouts. Numerical experiment, not a privacy protocol."""
import sys,struct,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'wsp'))
import dynamic as d
import compare
from dynamic import np,hashlib,X,y,Y,owner

# All methods use compressed, typed frames. 32 extra bytes acknowledge the received digest.
FMT=struct.Struct('<4sBBHHHI')
ACK=32
OPS=compare.OPS
UPLINK=('moments','pair','hist','fixed','pivot','bp')
METHODS=('moments','pair4','pair16','hist16','fixed','pivot','bp')
CHANNEL=dict(zip(METHODS,['moments','pair','pair','hist','fixed','pivot','bp']))
WIDTH={'moments':318,'pair4':318,'pair16':318,'hist16':318,'fixed':62,'pivot':177}
BINARY=(1<<np.arange(61,dtype='<u8'))
POS=np.where((np.isin(d.A,[1,13])|np.isin(d.B,[1,13]))&~np.isin(d.A,[0,47])&~np.isin(d.B,[0,47]))[0]+62
IDS={'fixed':np.arange(62,dtype='i4'),'pivot':np.r_[np.arange(62),POS].astype('i4')}
def frame(key,fold,step,account,n,raw):
    body=zlib.compress(raw,6)
    packet=FMT.pack(b'LC13',key,fold,step,account,n,len(body))+body
    return packet+hashlib.sha256(packet).digest()
def parse(packet):
    if len(packet)<FMT.size+32 or hashlib.sha256(packet[:-32]).digest()!=packet[-32:]:
        raise ValueError('frame')
    tag,key,fold,step,account,n,w=FMT.unpack_from(packet)
    if tag!=b'LC13' or len(packet)!=FMT.size+32+w:raise ValueError('size')
    return key,fold,step,account,n,zlib.decompress(packet[FMT.size:-32])
def unpack(mask):
    return ((mask[:,None]&BINARY)!=0).astype('u1')
def encode_counts(t):
    if t.max()>65535 or t.min()<0:raise ValueError('count')
    return t.astype('<u2',copy=False).tobytes()
def pair_counts(u,v):
    result=np.zeros((2,d.P,27),dtype='i4')
    for j in range(2):
        c=result[j]
        for k in np.unique(v):
            x=u[(u[:,47]==j)&(v==k)].astype(float)
            if not len(x):continue
            c[61,k]=len(x);c[:61,k]=x.sum(0);c[62:,k]=(x.T@x)[d.A,d.B]
    return result
def groups(x):return x[:,0]+2*x[:,47]
def compact(x,v,ids):
    w=len(ids)
    out=np.empty((4,w*(w+1)//2+w*27),'i4')
    tri=np.triu_indices(w)
    u=d.feat(x,ids)
    for j in range(4):
        ix=groups(x)==j
        h=u[ix]
        out[j]=np.r_[(h.T@h)[tri],(h.T@np.eye(27)[v[ix]]).ravel()]
    return out
def encode(tag,r,h=None):
    x,v=X[r],y[r]
    masks=x@BINARY
    if tag=='bp':
        return r.astype('<u2').tobytes()+masks.tobytes()+v.tobytes()
    if tag in IDS:return encode_counts(compact(x,v,IDS[tag]))
    if tag=='moments':
        ed=d.Editor(h)
        ed.change(r,1)
        return encode_counts(ed.z)
    if tag=='pair':
        masks,c=np.unique(masks,return_counts=True)
        return encode_counts(pair_counts(x,v))+masks.tobytes()+encode_counts(c)
    if tag=='hist':
        rec=np.empty(len(r),dtype=[('m','<u8'),('v','u1')])
        rec['m']=masks;rec['v']=v
        s,c=np.unique(rec,return_counts=True)
        return s['m'].tobytes()+s['v'].tobytes()+encode_counts(c)
    raise ValueError('type')
def decode(tag,b,n):
    if tag in IDS or tag=='moments':
        shape=(2,d.T) if tag=='moments' else (4,-1)
        return np.frombuffer(b,'<u2').reshape(shape)
    if tag=='bp':
        assert len(b)==11*n
        return np.frombuffer(b,'<u2',n),np.frombuffer(b,'<u8',n,2*n),np.frombuffer(b,'u1',n,10*n)
    if tag=='pair':
        cars=d.P*27*4
        m=(len(b)-cars)//10
        a=np.frombuffer(b,'<u2',2*d.P*27).reshape(2,d.P,27)
        u=np.frombuffer(b,'<u8',m,cars)
        w=np.frombuffer(b,'<u2',m,cars+8*m)
        assert len(b)==cars+10*m and a[:,61].sum()==n
        assert w.sum()==n and ((u>>61)==0).all() and np.all(w>0)
        return a,u,w
    if tag=='hist':
        m=len(b)//11
        u=np.frombuffer(b,'<u8',m)
        v=np.frombuffer(b,'u1',m,8*m)
        w=np.frombuffer(b,'<u2',m,m*9)
        assert len(b)==11*m and w.sum()==n and v.max()<27
        return u,v,w
    raise ValueError(tag)
def rank_lower(m):
    # Rank over F2 lower-bounds real rank. No recovery of labels is attempted.
    x=unpack(m)
    U=np.column_stack([x,np.ones(len(x),dtype='u1'),x[:,d.A]*x[:,d.B]])
    rows=np.packbits(U,axis=1)
    pivots={}
    for r in rows:
        b=int.from_bytes(r,'little')
        while b:
            k=b.bit_length()
            if k not in pivots:
                pivots[k]=b
                break
            b^=pivots[k]
    return len(pivots)
def rank_info(mask):
    out=[]
    for bit in (0,1):
        m=mask[((mask>>47)&1)==bit]
        if len(m):out.append([len(m),rank_lower(m)])
    return out

class Registry:
    # Persistent state is only compressed active owner frames. Rebuild on edit.
    def __init__(self,tag,fold):
        self.tag=tag; self.fold=fold;self.packets={}
    def update(self,p,step):
        key,fold,j,o,n,b=parse(p)
        if key!=UPLINK.index(self.tag) or fold!=self.fold or j!=step:raise ValueError('route')
        if not n:
            if o not in self.packets or b:raise ValueError('absent')
            del self.packets[o]
        else:
            if o in self.packets:raise ValueError('duplicate')
            self.packets[o]=p
    def size(self):return sum(map(len,self.packets.values()))
    def records(self):
        for o,p in sorted(self.packets.items()):
            _,_,j,_,n,b=parse(p)
            yield o,j,decode(self.tag,b,n)

def solve(H,C,lam):
    g=H.astype(float)
    g.flat[::len(g)+1]+=lam
    return d.solve(g,C.astype(float),assume_a='pos',check_finite=False)
def stats(reg):
    total=None
    for _,_,z in reg.records():
        if total is None:total=z.astype('i4')
        else:total+=z
    return total
def fixed(reg):
    t=stats(reg)
    model=[]
    ids=IDS[reg.tag];n=len(ids)
    ix=np.triu_indices(n);s=len(ix[0])
    for a in t:
        g=np.zeros((n,n))
        g[ix]=a[:s]
        g[ix[1],ix[0]]=a[:s]
        model.append((ids,solve(g,a[s:].reshape(n,27),16)))
    return model
def moments(reg,h):
    # Same integer sums, solving path and readout as the original Editor.
    ed=d.Editor(h);ed.z=stats(reg)
    return ed.fit(),ed.z
def weighted(mask,weights,c,lam):
    u,rev=np.unique(mask,return_inverse=True)
    f=np.bincount(rev,weights=weights)
    x=unpack(u)
    model=[]
    for j in range(2):
        ids=d.choose(c[j],256)
        k=x[:,47]==j
        V=d.feat(x[k],ids)
        H=V.T@(V*f[k,None])
        model.append((ids,solve(H,c[j,ids],lam)))
    return model
def compressed(reg,lam):
    parts=[a for _,_,a in reg.records()]
    if reg.tag=='pair':
        counts=np.zeros((2,d.P,27),dtype='i4')
        for a,_,_ in parts:counts+=a
        m,w=(np.concatenate([a[k] for a in parts]) for k in [1,2])
    else:
        m,v,w=map(np.concatenate,zip(*parts))
        counts=pair_counts(unpack(np.repeat(m,w.astype(int))),np.repeat(v,w.astype(int)))
    return weighted(m,w,counts,lam)

class Anchor:
    def __init__(self):self.seed=None;self.ids=None
    def size(self):return 0 if self.seed is None else self.ids.nbytes+sum(a.nbytes for a in self.seed)
    def fit(self,reg):
        table=list(reg.records())
        ids,mask,v=map(np.concatenate,zip(*(a for _,_,a in table)))
        initial=np.concatenate([np.full(len(a[0]),j==0,bool) for _,j,a in table])
        order=np.argsort(ids)
        ids,mask,v,initial=ids[order],mask[order],v[order],initial[order]
        x=np.column_stack([unpack(mask),np.ones(len(mask))]);t=np.eye(27)[v]
        if self.seed is None or not np.array_equal(ids[initial],self.ids):
            self.seed=compare.bp(x[initial],t[initial],8)
            self.ids=ids[initial].copy()
        r=np.flatnonzero(~initial)
        if not len(r):return self.seed
        q=np.flatnonzero(initial)
        picks=np.random.default_rng(731).choice(q,min(len(q),len(r)),replace=False)
        a=np.sort(np.r_[picks,r])
        return compare.bp(x[a],t[a],1,self.seed)

def pack_model(model,name,bits):
    a=model if name=='bp' else [w for _,w in model]
    ids=b'' if name=='bp' else b''.join(j.astype('<u2').tobytes() for j,w in model)
    w=np.concatenate([z.ravel() for z in a])
    if bits==64:return ids+w.astype('<f8').tobytes()
    norm=float(np.abs(w).max())
    q=2**(bits-1)-1
    exponent=math.floor(math.log2(q/norm))
    codes=np.rint(w*2**exponent)
    assert np.max(np.abs(codes))<=q
    return ids+struct.pack('<b',exponent)+codes.astype('<i'+str(bits//8)).tobytes()
import math
def receive(blob,name,bits,rows):
    if name=='bp':start=0
    else:
        n=WIDTH[name]
        groups_count=4 if name in IDS else 2
        start=2*n*groups_count
        ids=np.frombuffer(blob,'<u2',n*groups_count).reshape(groups_count,n).astype('i4')
    if bits==64:w=np.frombuffer(blob,'<f8',offset=start)
    else:
        a=struct.unpack_from('<b',blob,start)[0]
        w=np.frombuffer(blob,'<i'+str(bits//8),offset=start+1).astype('f8')*(2.**-a)
    if name=='bp':
        return (np.tanh(compare.bpx(rows)@w[:62*48].reshape(62,48))@w[62*48:].reshape(48,27)).argmax(1)
    model=list(zip(ids,w.reshape(groups_count,n,27)))
    if name in IDS:
        out=np.zeros((len(rows),27))
        for i,(j,v) in enumerate(model):
            a=groups(X[rows])==i
            out[a]=d.feat(X[rows[a]],j)@v
    else:out=d.scores(model,rows)
    return out.argmax(1)
