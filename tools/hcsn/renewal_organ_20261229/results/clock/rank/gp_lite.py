"""Cold GP port. Existing v2 streams + RankGate state; no corpus, learned cache or labels."""
from pathlib import Path
import ctypes as C
from functools import lru_cache
import subprocess,os,tempfile,hashlib
import numpy as np
import clock_fast as fast
import clock_bayes as cb
import clock_guard as guard
import gp_port as ref

HERE=Path(__file__).resolve().parent
FLAGS=['-std=c11','-O3','-ffp-contract=off','-fno-fast-math','-fPIC','-shared']
PINS={ref:'bf1d1527711ae4e0c1557f80b7e525f5cc052cb0dab5fd66c82271dc2da1e3d6',
      fast:'63d89c1f9b814cfd534d372ebf8d8ef00b0e84a9cc85142b067f7e299d7090fd',
      cb:'b45606ce8c3424bf140b767bdd584403b5d03fa8f1e8d5d1752d7ce1a47ba96d',
      guard:'5ab6c128037ef1d16fa12860d99099c96ec29d82d14556beec83de6ee2c9c396'}
def build():
    """Compile a trusted local source, never a model-supplied program."""
    with tempfile.TemporaryDirectory(dir=HERE,prefix='gp_cc_') as d:
        tmp=Path(d)/'local.so'
        subprocess.run(['/usr/bin/cc',*FLAGS,'gp_lite.c','-o',str(tmp),'-lm'],check=True,
            cwd=HERE,env={**os.environ,'TMPDIR':d})
        os.replace(tmp,HERE/'local_gp_lite.so')

def blocks(n):
    table=np.array(cb._tables(n),dtype=np.float64)
    # h=0 components 0,3,6; forced switch 9. Every block boundary is aligned to 8.
    table=table[:,:,[1,2,4,5,7,8,10,11],:]
    mats=np.empty((3,256,4,8),dtype='d')
    for b,t0 in enumerate((0,n//2,3*n//4)):
        i=np.ones((256,8));o=np.zeros_like(i)
        A,B,C,D=i,o,o,i
        for t in range(8):
            ix=1-((np.arange(256)>>t)&1)
            a,c,d,e=table[t0+t,ix].transpose(2,0,1)
            A,B,C,D=a*A+c*C,a*B+c*D,d*A+e*C,d*B+e*D
        mats[b]=np.stack((A,B,C,D),axis=1)
    for t in range(0,n,8):
        r=(0,n//2,3*n//4)[int(t>=n//2)+int(t==3*n//4)]
        ref.require(np.array_equal(table[t:t+8],table[r:r+8]),'phase mask')
    def fixed(k):
        return sum((32*a)**(n-k)*(32*(20-a))**k for a in (13,16,19))
    stats=np.array([[fixed(k),fixed(n-k)]for k in range(n+1)],'d')
    return np.r_[mats.ravel(),stats.ravel()]

class Fast:
    """One local engine for both lengths and policies. Immutable trusted parent required."""
    def __init__(self,cells,contract,*,guard_margin=1.e-8):
        for mod,h in PINS.items():
            ref.require(hashlib.sha256(Path(mod.__file__).read_bytes()).hexdigest()==h,'program drift')
        ref.require(contract==guard.rule() and len(cells)==2,'frozen v2')
        for a,b in zip(cells.values(),fast.load_cells().values()):
            ref.require(a.identity==guard.make(b).identity,'cell identity/order')
        ref.require(1.e-8<=guard_margin<=8.,'uncertainty guard')
        self.margin=float(guard_margin)
        self.cells,self.contract=cells,contract
        lib=C.CDLL(str(HERE/'local_gp_lite.so'))
        ref.require(lib.gp_init()==1,'rounding')
        self.run=lib.gp_eval
        self.run.argtypes=[C.c_int]*4+[C.c_uint64]*2+[C.c_int]+[C.c_double]*2+[C.c_void_p]*5
        self.run.restype=C.c_int
        self.mats={n:blocks(n) for n in (32,96)}
        self.bank=np.r_[fast.table().ravel(),np.exp(-1.),-np.expm1(-1.),float(np.float32(1./3))]
        ref.require(self.bank.size==123 and self.bank.dtype==np.float64,'bank')
        for a in (*self.mats.values(),self.bank):a.setflags(write=False)
        self.M={n:m.ctypes.data for n,m in self.mats.items()}
        self.B=self.bank.ctypes.data
        self.bytes=self.bank.nbytes+sum(a.nbytes for a in self.mats.values())
    def _decision(self,n,neg,r,pay,T,keys=None,values=None):
        costs=(C.c_int*3)()
        i,j,k=neg if len(neg)==3 else (neg[0],-1,0)
        rc=self.run(n,i,j,k,r&((1<<64)-1),r>>64,pay,float(T),self.margin,
                  self.M[n],self.B,C.addressof(costs),keys,values)
        return rc,tuple(costs)
    def audit(self,gate,base):
        neg,r,d=gate.address(base)
        ref.require(d>0,'empty')
        keys=np.empty((1024,2),'u8');vals=np.empty((1024,5),'d')
        rc,(l,_,_)=self._decision(gate.n,neg,r,8,1,keys.ctypes.data,vals.ctypes.data)
        ref.require(rc==1,'diagnostic')
        return keys[:l].copy(),vals[:l].copy()
    def finish(self,gate,base,fee,p,m):
        """Same exact mass inputs. Costs=(size, block evaluations, ACTs, reason, fallback peers).
        reason=-1 trivial, 0 beaten, 1 winner, 2..9 deferred to full gp_port.
        """
        ref.require(base in (-1,1) and fee in (8,16) and gate.t==gate.n,'ports')
        ref.require(ref.count(gate.n,p,m)==gate.n-sum(gate.k),'mass/counter')
        neg,r,d=gate.address(base)
        u,v=(sum(p),sum(m)) if base>0 else (sum(m),sum(p))
        if 2*sum(neg)>=gate.n or 64*(v-u)<=fee*u or d==0:
            return base,(0,0,0,-1,0)
        rc,z=self._decision(gate.n,neg,r,fee,v-u)
        if rc in (0,1):return (-base if rc else base),(*z,rc,0)
        action,old=gate.finish(base,fee,p,m,self.cells,self.contract)
        return action,(*z,rc,old[0])
