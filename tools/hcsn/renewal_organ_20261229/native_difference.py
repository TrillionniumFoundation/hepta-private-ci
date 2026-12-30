"""HIA bias editor for 10 classes. Uses a separate output buffer for every candidate."""
from pathlib import Path
import sys,time,json,ctypes as ct
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from command_difference import Difference,check

LIB='e11d2df31e343147e19c8867e3847e1bf300921eba19d07de471e537202098db'
Q=2**31
S=2**24
LIMIT=121*2**55

def library(path):
    check(sha256(path.read_bytes()).hexdigest()==LIB,'approved HIA machine code')
    lib=ct.CDLL(str(path.resolve()))
    for f in (lib.bias_add,lib.bias_solve):
        f.argtypes=[ct.c_void_p,ct.c_size_t]*3
        f.restype=ct.c_uint64
    return lib
def call(f,*xs):
    args=[]
    for x in xs:
        check(x.dtype==np.dtype('<i8') and x.flags.c_contiguous and x.flags.aligned,'shape')
        args.extend((x.ctypes.data,x.nbytes))
    return f(*args)

class NativeDifference:
    def __init__(self,bias,lib):
        self.lib=lib
        self.initial=np.array(bias,dtype='<i8')
        check(self.initial.shape==(10,) and self.initial.min()>=-Q and self.initial.max()<=Q,'origin')
        self.F=np.zeros((11,11),dtype='<i8')
        self.F[10,:10]=-Q-self.initial
        self.F[:10,10]=self.initial-Q
        self.F[:10,:10]=self.F[:10,10:11]+self.F[10:11,:10]
        np.fill_diagonal(self.F,0)
        self.n=0
    def add(self,scores,j):
        check(0<=int(j)<10 and int(j)==j and len(scores)==10,'class')
        s=np.array([*scores,j],dtype='<i8')
        check(s.min()>=-LIMIT and s.max()<=LIMIT,'physical score')
        trial=np.full((11,11),-77,dtype='<i8')
        status=call(self.lib.bias_add,self.F,s,trial)
        if status==2:
            check((trial==-77).all(),'infeasible scratch damage')
            return False
        check(status==0 and trial.min()>=-4*Q and trial.max()<=4*Q and
              not np.diag(trial).any(),'commit')
        self.F=trial
        self.n+=1
        return True
    def solve(self):
        out=np.zeros(11,dtype='<i8')
        check(call(self.lib.bias_solve,self.F,self.initial,out)==0,'solution')
        x=np.r_[out[:10]-self.initial,0]
        check((x[:,None]+self.F<=x[None,:]).all() and max(abs(x))==out[-1] and
              max(abs(out[:10]))<=Q,'solution check')
        return out[:10].copy(),int(out[10])
    def snapshot(self):
        return sha256(self.F.astype('<i8').tobytes()).hexdigest()

def stress(path):
    begin=time.monotonic()
    lib=library(path)
    a=np.zeros(121,dtype='<i8')
    b=np.zeros(11,dtype='<i8')
    bad=0
    for fn,shapes in [(lib.bias_add,(121,11,121)),(lib.bias_solve,(121,10,11))]:
        for j in range(3):
            for u in (-1,1):
                buffers=[np.full(s+u*int(i==j),9,dtype='<i8') for i,s in enumerate(shapes)]
                check(call(fn,*buffers)==1 and all((x==9).all() for x in buffers),'length check')
                bad+=1
    for target in (-1,10,2**40):
        b[-1]=target
        scratch=np.full(121,-7,dtype='<i8')
        check(call(lib.bias_add,a,b,scratch)==1 and (scratch==-7).all(),'target check')
        bad+=1
    rng=np.random.default_rng(23659)
    seen=kept=odd=ties=0
    for j in range(160):
        init=rng.integers(-Q,Q+1,size=10)
        if j%3==0:init[:]=0
        if j%3==1:init[:2]=[-Q,Q]
        py=Difference(init);machine=NativeDifference(init,lib)
        for i in range(64):
            s=rng.integers(-2**34,2**34,size=10)
            if i==0:s[:]=0
            if i==1:s[:]=np.array([LIMIT,-LIMIT]*5,dtype='<i8')
            if i%7==2:s=rng.choice(np.array([-S-1,-S,-S+1,-1,0,1,S-1,S,S+1]),10)
            t=int(rng.integers(10))
            before=machine.snapshot()
            x=machine.add(s,t)
            y=py.add(s,t)
            if x!=y or machine.snapshot()!=py.snapshot():raise ValueError(('closure',j,i,x,y))
            check(x or before==machine.snapshot(),'mutation')
            u,r=machine.solve();v,c=py.solve()
            check(r==c and np.array_equal(u,v),'minimum')
            seen+=1;kept+=int(x);odd+=int(int(py.F[:10,:10].max())%2)
            ties+=int(len(set(s.tolist()))<10)
    return dict(cases=seen,accepted=kept,rejected=seen-kept,invalid=bad,odd=odd,
        tied_input=ties,library=LIB,elapsed=time.monotonic()-begin,passes=True)

if __name__=='__main__':print(json.dumps(stress(Path(sys.argv[1])),sort_keys=True,indent=2))
