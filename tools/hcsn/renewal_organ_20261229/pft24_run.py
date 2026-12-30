"""Nonnegative endpoint edits. Exhaustive replay from target 0 through Q24."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import base64,ctypes as ct
import numpy as np
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from pft24_build import ELF
from history_field_ticks_certificate import Q,W,BASE,LOW,HIGH,PERIOD,DIRECTION,projection,cost4
def need(x):
    if not x:raise ValueError('PFT invariant')
def fp(x):return sha256(x).hexdigest()
class Writer:
    def __init__(self,path):
        b=path.read_bytes()
        if path.suffix=='.b64':b=base64.b64decode(b,validate=True)
        need(fp(b)==ELF)
        with TemporaryDirectory()as d:
            p=Path(d)/'pft24.so'
            p.write_bytes(b)
            self.lib=ct.CDLL(str(p))
        self.fn=self.lib.pft24
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
    def raw(self,commands,start,out):
        need(all(z.dtype=='<i8' and z.flags.c_contiguous for z in (commands,start,out)) and out.flags.writeable)
        return self.fn(commands.ctypes.data,commands.nbytes,start.ctypes.data,start.nbytes,out.ctypes.data,out.nbytes)
    def apply(self,changes,prior=BASE):
        need(type(prior)is int and 0<=prior<=Q)
        need(len(changes)>0 and len(changes)<=8192)
        if isinstance(changes,np.ndarray):need(changes.dtype=='<i8' and changes.ndim==1)
        else:need(all(type(x)is int and -2**63<=x<2**63 for x in changes))
        moves=np.ascontiguousarray(changes,dtype='<i8')
        rows=np.full((len(moves),7),-1,dtype='<i8')
        need(self.raw(moves,np.array([prior],dtype='<i8'),rows)==0)
        return rows

def energy(x):
    a,b,c=x.T
    return 9*a*a+14*b*b-4*b*c+6*c*c

class Oracle:
    def __init__(self):
        self.base=np.array(W,dtype='<i8')
        self.lut=np.array([projection(i)for i in range(PERIOD)],dtype='<i8')
    def reference(self,u):
        n=u-BASE
        q,j=np.divmod(n,PERIOD)
        w=self.lut[j]+q[:,None]*DIRECTION+self.base
        # Underflow of the unbounded solution. Check the face at zero energy price
        # with both time coordinates bracketing the real minimum, including endpoints.
        k=w[:,1]<0
        need(np.array_equal(k,n<LOW))
        if k.any():
            z=u[k]
            frac=12*(z-BASE)+124*W[1]
            mid=W[0]+frac//33
            variants=[]
            for dt in (0,1):
                t=np.minimum(np.maximum(mid+dt,0),z//2)
                variants.append(np.stack((t,np.zeros_like(t),z-2*t),axis=-1))
            a,b=variants
            old=energy(a-self.base)
            new=energy(b-self.base)
            need(((old!=new)|(a[:,0]==b[:,0])).all())
            w[k]=np.where((old<=new)[:,None],a,b)
        return w
def sweep(engine):
    oracle=Oracle()
    h=sha256()
    prior=BASE
    stats=np.zeros(3,dtype='<i8')
    largest=0
    recovered=0
    minimum=Q
    for first in range(0,Q+1,8192):
        u=np.arange(first,min(Q+1,first+8192),dtype='<i8')
        moves=np.ones_like(u)
        moves[0]=first-prior
        result=engine.apply(moves,prior)
        prior=int(u[-1])
        h.update(result.tobytes())
        w=result[:,3:6]
        need((result[:,0]==1).all() and (u==result[:,1]).all() and (result[:,2]==0).all())
        need((w>=0).all() and (w<=Q).all() and (w@np.array([2,10,1])==u).all())
        need((w==oracle.reference(u)).all())
        cost=energy(w-W)
        need((cost==result[:,6]).all() and (cost<=4*Q*Q).all())
        largest=max(largest,int(cost.max()))
        minimum=min(minimum,int(cost.min()))
        recovered+=int((u<BASE+LOW).sum())
        stats+=(w==0).sum(0)
    need(prior==Q and recovered==3317796 and minimum==0)
    return dict(count=Q+1,restored=recovered,sha256=h.hexdigest(),zeros=stats.tolist(),largest=largest)
def controls(op):
    moves=[1,1,-2,-BASE,-1,Q,1,-2**63,2**63-1,BASE-Q,0]
    got=op.apply(moves)
    targets=[BASE+1,BASE+2,BASE,0,0,Q,Q,Q,Q,BASE,BASE]
    need(np.array_equal(got[:,1],targets))
    need(np.array_equal(got[:,0],[1,1,1,1,0,1,0,0,0,1,1]))
    need(np.array_equal(got[:,3:6],Oracle().reference(np.array(targets))))
    need(np.array_equal(got[2],got[-1]))
    # Replay a long stream with a distinct partition and independent scalar acceptance checks.
    rng=np.random.default_rng(122930)
    cmd=rng.integers(-Q,Q+1,size=8192,dtype='<i8')
    y=op.apply(cmd)
    init=BASE
    want=[]
    accept=[]
    for m in cmd.tolist():
        ok=0<=init+m<=Q
        if ok:init+=m
        want.append(init)
        accept.append(int(ok))
    need(np.array_equal(y[:,0],accept) and np.array_equal(y[:,1],want))
    need(np.array_equal(y[:,3:6],Oracle().reference(np.array(want))))
    again=np.vstack([op.apply(cmd[i:i+101],int(y[i-1,1]) if i else BASE)for i in range(0,len(cmd),101)])
    need(np.array_equal(y,again))
    # A closed loop in the observed endpoint does not change the committed weights.
    v=op.apply([1,1,-2]*2730)
    need((v[2::3]==got[-1]).all())
    x=np.zeros(8193,dtype='<i8')
    out=np.zeros((8193,7),dtype='<i8')
    b=np.array([BASE],dtype='<i8')
    for cmd0,before,target in ((x,b,out),(x[:0],b,out[:0]),(x[:1],b,out[:2]),
            (x[:1],x[:2],out[:1]),(x[:1],b*10,out[:1]),(x[:1],-b,out[:1])):
        need(op.raw(cmd0,before,target)==1)
    t=[3858760,13421773,BASE+LOW-1,0,Q,BASE]
    panels=op.apply([x1-x0 for x0,x1 in zip([BASE]+t,t)])
    return dict(example=got.tolist(),edits=panels.tolist(),cycles=2730,stream=fp(y.tobytes()),
                length=len(y),accepted=sum(accept),rejected=len(y)-sum(accept),invalid=6)
def main(elf,full):
    op=Writer(elf)
    result=dict(code=fp(Path(__file__).read_bytes()),elf=ELF,controls=controls(op))
    if full:result['sweep']=sweep(op)
    return result
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1]),sys.argv[2:]!=['--quick']),sort_keys=True,indent=1))
