"""Bounded Q24 affine decisions. Prechecked buffers, independent int64 and FP64 comparisons."""
import sys,json,ctypes as ct
from pathlib import Path
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import phone_manual as design
Q=1<<24

def check(x,s):
    if not x:raise ValueError(s)
def quantize(x):
    check(np.isfinite(x).all() and float(np.max(np.abs(x)))<=1.,'domain')
    return np.ascontiguousarray(np.rint(x*Q),dtype='<i8')

def weights():
    w,b=design.rows()
    return np.column_stack((4*w,b))/32.

def readout(lib,x,w,expect=0,words=11):
    out=np.full((words,),-9,dtype='<i8')
    f=lib.acoustic_q24
    f.argtypes=[ct.c_void_p,ct.c_size_t]*3
    f.restype=ct.c_uint64
    argv=[]
    for a in (x,w,out):
        check(a.dtype==np.dtype('<i8') and a.flags.c_contiguous and a.flags.aligned,'abi')
        argv.extend((a.ctypes.data,a.nbytes))
    check(f(*argv)==expect,'native status')
    if expect:check(np.all(out==-9),'invalid-length write')
    return out

def native(path,identity):
    check(sha256(path.read_bytes()).hexdigest()==identity,'shared library')
    return ct.CDLL(str(path.resolve()))

def evaluate(lib,raw):
    check(raw.ndim==2 and raw.shape[1]==120,'layout')
    x=np.column_stack((raw/4.,np.ones(len(raw))))
    w=weights()
    xi,wi=quantize(x),quantize(w)
    return compare(lib,x,w,xi,wi)

def compare(lib,x,w,xi,wi):
    y=np.array([readout(lib,a,wi) for a in xi])
    ref=xi@wi.T
    check(np.array_equal(ref,y[:,:10]) and np.array_equal(ref.argmax(1),y[:,10]),'Q48 scores')
    score=x@w.T
    # Conservative dot product guard includes a FP64 comparison allowance.
    bounds=(abs(x).sum(1)[:,None]+abs(w).sum(1)[None,:])/(2*Q)+121/(4*Q*Q)+1e-11
    error=np.abs(y[:,:10]/(Q*Q)-score)
    check(np.all(error<=bounds),'roundoff')
    j=score.argmax(1)
    lo=(score-bounds)[np.arange(len(j)),j]
    others=score+bounds
    others[np.arange(len(j)),j]=-np.inf
    certified=lo>others.max(1)
    flips=j!=y[:,10]
    check(not (flips & certified).any(),'margin')
    return dict(rows=len(j),max_restored_error=float(32*error.max()),
            max_per_logit_bound=float(32*bounds.max()),certified=int(certified.sum()),
            undecided=int((~certified).sum()),different_argmax=int(flips.sum()),
            different_int64=0),y[:,10]

def smoke(lib):
    a=np.full(121,Q,dtype='<i8')
    w=np.full((10,121),-Q,dtype='<i8')
    y=readout(lib,a,w)
    check(y[-1]==0 and (y[:-1]==-121*Q*Q).all(),'lower')
    w[-1]=Q
    y=readout(lib,a,w)
    check(y[-1]==9 and y[9]==121*Q*Q,'upper')
    w[0]=Q
    check(readout(lib,a,w)[-1]==0,'tie')
    readout(lib,a[:-1],w,1)
    readout(lib,a,w[:-1],1)
    readout(lib,a,w,1,10)
    rejects=0
    for v in (-1.00001,1.00001,np.nan,np.inf):
        try:quantize(np.array([v]))
        except ValueError:rejects+=1
    check(rejects==4,'range checks')
    t=np.arange(2048*120,dtype=np.int64).reshape(-1,120)
    u=((t*37+t//13+5)%4093-2046)/650
    stats,_=evaluate(lib,u)
    return dict(corner_controls=3,length_controls=3,domain_controls=4,generated_rows=stats)
if __name__=='__main__':
    lib=native(Path(sys.argv[1]),sys.argv[2])
    print(json.dumps(smoke(lib),sort_keys=True,indent=2))
