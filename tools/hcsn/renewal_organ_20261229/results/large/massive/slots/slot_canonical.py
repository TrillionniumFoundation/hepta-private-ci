"""Re-center the whole readout and certify rounding after adding arbitrary binary addresses."""
from slot_write import *
from fractions import Fraction as F
import math
NCLASS=60
SIZES=('0.1B','0.5B','1B')
WRITE='32ebe38df9989f26845b377d4d86c4ecd24d90cf8627470e84d6e92820f126e6'
def width(x):
    # Every nonzero entry of the cast matrix is an exact multiple of 2**-w.
    x=x.astype(float)
    need(np.isfinite(x).all()and x.any(),'finite')
    return max(0,53-int(np.frexp(x[x!=0])[1].min()))
def certify(H,W,C):
    # Balanced radix packs the 60 signed outputs. Work exclusively with exact Python integers.
    n,d=H.shape
    need(n==512 and W.shape==(NCLASS,d) and C.shape==(n,NCLASS),'domain')
    W=W.astype(float)
    H=H.astype(float)
    a,b=width(H),width(W)
    k=a+b
    need(4<=k<=900,'exponents')
    hx=np.ldexp(H,a);wx=np.ldexp(W,b)
    term_max=int(abs(hx).max())*int(abs(wx).max())*d
    need(n*term_max<1<<(50+k),'magnitude')
    stride=2+term_max.bit_length()
    base=1<<stride
    mask=base-1
    vector=[sum(int(t)<<(j*stride)for j,t in enumerate(column))for column in wx.T]
    worst=0;up=[0]*NCLASS;down=[0]*NCLASS
    for row,code in zip(hx,C):
        word=sum(int(x)*w for x,w in zip(row,vector))
        for j,v in enumerate(code):
            z=word&mask
            if z>=base//2:z-=base
            need(abs(z)<=term_max,'bound')
            word=(word-z)>>stride
            r=z-(int(v)<<(k-4))
            worst=max(worst,abs(r))
            if r<0:down[j]-=r
            else:up[j]+=r
        need(word==0,'tail')
    residual=F(max(up+down),1<<k)
    # Consecutive rounded multiplies and adds. A full binary reduction has depth <= n-1.
    ops=n+d+2
    rounding=F(ops,2**53-ops)*F(n*term_max,1<<k)
    total=rounding+residual
    need(total<F(1,32),'not safe for post-sum Q4 rounding')
    return dict(atom_max=float(F(worst,1<<k)),combination_max=float(residual),rounding=float(rounding),
        total=float(total),numerator=total.numerator,denominator=total.denominator,
        n=n,d=d,a=a,b=b,stride=stride,positive=up,negative=down)
def pinned(p,h):
    z=p.read_bytes()
    need(sha(z)==h,'file identity')
    return json.loads(z)
def original(bank,storage,patch,size):
    meta=pinned(patch/'slot_write.json',WRITE)
    src=pinned(storage/'mass_store.json',LOCK)['models'][size]
    prior=storage/src['file']
    mod=patch/'slot_heads.npz'
    need(sha(prior.read_bytes())==src['sha256']and sha(mod.read_bytes())==meta['sha256'],'weights')
    with np.load(prior,allow_pickle=False)as init,np.load(mod,allow_pickle=False)as f:
        W=init['selected']
        need(np.array_equal(W[ROWS],f['prior_'+size]),'origin')
        W[ROWS]=f['both_'+size]
    H,_=source(bank,size,Extension().M)
    C=codes(H,W)
    r=meta['arms'][size]['both']
    need(digest(C)==r['code'] and digest(W)==r['weights'],'address repeat')
    return H,W,C
def write(d,bank,storage,patch):
    records={}
    for size in SIZES:
        H,W,C=original(bank,storage,patch,size)
        need(H.dtype==np.dtype('<f8')or H.dtype==np.dtype('<f4'),'hidden')
        h=H.astype(float)
        Q,R=np.linalg.qr(h.T,mode='reduced')
        r=C.astype(float)/16-h@W.astype(float).T
        step=Q@np.linalg.solve(R.T,r)
        V=(W.astype(float)+step.T).astype('<f4')
        need(np.array_equal(C,codes(h,V)),'preserve')
        name='canonical_'+size+'.npy'
        f=d/name
        with f.open('xb')as stream:np.save(stream,V,allow_pickle=False)
        A=np.load(f,allow_pickle=False)
        need(digest(A)==digest(V),'readback')
        cert=certify(H,A,C)
        records[size]=dict(file=name,sha256=sha(f.read_bytes()),source=digest(W),matrix=digest(H),
            code=digest(C),saved=digest(A),edits=int((A!=W).sum()),before=float(abs(r).max()),
            residual=float(abs(h@A.astype(float).T-C.astype(float)/16).max()),
            norm=float(np.linalg.norm(A.astype(float)-W)),certificate=cert)
        print(size,records[size]['edits'],cert['total'],flush=True)
    save(d,'slot_canonical.json',dict(origin=WRITE,records=records))
