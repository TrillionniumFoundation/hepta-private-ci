from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/"joint_export"),str(E/"joint_portable"),str(E.parent/"work"/"np")]

"""No answer table. Decode by propagating a reachable threshold forward."""
from codec import F,np,check,Profile
from bounded import Bounded,path
from exhaust import invariant,extend,tables,unpack

class Frontier:
    def __init__(self,key="sty"):
        self.profile=Bounded() if key=="bounded" else Profile(key)
        p=self.profile
        if key=="bounded":
            w=np.exp(-p.lam*p.t)
            c=p.write(np.zeros(2,F),np.zeros(2,F),np.arange(2))[1]
            self.table=w[None],c[None]
        else:self.table=tables(p)
        self.root=invariant(p,self.table)
        self.upper=self.root[1][0]
        self.limit={"sty":14,"robust":17,"three":13,"robust3":16,"bounded":16,"clip":13}[key]

    def read(self,a,h):
        check(a.dtype==F and 0<=h<=self.limit and np.isfinite(a).all(),"state or age")
        w,c=self.table
        y=np.zeros(a.shape,'u4')
        for j in range(h):
            boundary=np.full_like(a,self.upper)
            for _ in range(self.profile.steps):boundary=w[0,0]*boundary+c[0,0]
            # y holds j recovered more-recent digits. Bit zero is
            # the oldest recovered one, hence is propagated first.
            for k in range(j):
                bit=(y>>k)&1
                for _ in range(self.profile.steps):
                    boundary=w[0,bit]*boundary+c[0,bit]
            y=2*y+(a>boundary)
        return y

def scan(key):
    d=Frontier(key);p=d.profile
    lo,hi=(np.array([a],F) for a,seq in d.root)
    rows=[]
    for h in range(1,d.limit+2):
        lo,hi=extend(p,d.table,lo,hi)
        if h<=d.limit:
            check((lo[1:]>hi[:-1]).all())
            y=np.arange(2**h,dtype='u4')
            for v in (lo,hi):
                check(np.array_equal(d.read(v,h),y))
            rows.append(dict(h=h,count=len(y),gap=float((lo[1:]-hi[:-1]).min()),
                default_unsafe=int(((p.decode(lo,h)!=y)|(p.decode(hi,h)!=y)).sum())))
        else:
            overlap=np.flatnonzero(lo[1:]==hi[:-1])
            check(len(overlap)>0)
            i=int(overlap[0])
            prefix=max(len(q) for _,q in d.root)
            # Equal-length older prefixes that attain extrema.
            seq0=[1]*prefix+unpack(i,h)
            seq1=[0]*prefix+unpack(i+1,h)
            a,b=path(p,seq0);c,g=path(p,seq1)
            check(a==c==hi[i]==lo[i+1] and seq0[-h:]!=seq1[-h:])
            collision=dict(h=h,left=seq0,right=seq1,ready=a,boundary=[b,g],
                           total_equal_pairs=len(overlap),known_lengths=len(seq0))
    return dict(recoverable=d.limit,threshold_upper=float(d.upper),proof=rows,
                first_equal_ready=collision)

def run():
    return {k:scan(k) for k in ("sty","three","clip","robust","robust3","bounded")}
if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
