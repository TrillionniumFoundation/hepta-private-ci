"""Witnessed order promotion and finite-population integer bounds."""
from task import *
import math
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
sys.path.insert(0,str(HERE.parent/'stem_capacity'))
from bank import physical,events
S=1<<24
def form(x,N,robust):
    m,k=x.shape
    eye=np.eye(m)
    ub=np.vstack([np.hstack((x,-eye)),np.hstack((-x,-eye))])
    if robust:ub=np.vstack([ub,np.r_[np.zeros(k),np.ones(m)]])
    return dict(A_ub=csr_matrix(ub),A_eq=csr_matrix(np.r_[np.ones(k),np.zeros(m)][None,:]),
                b_eq=[N],bounds=(0,None),method='highs')
class Family:
    def __init__(self,N,Q,y,eta):
        self.N=N
        self.Q=np.asarray(Q,dtype=int)
        self.y=np.asarray(y,dtype=np.int64)
        self.eta=int(eta)
        self.x=INC[self.Q]
        self.m=len(Q)
        self.eq=dict(A_eq=csr_matrix(np.vstack([np.ones(M),self.x])),b_eq=np.r_[N,self.y],
                     bounds=(0,None),method='highs')
        if eta:self.robust=form(self.x,N,True)|dict(b_ub=np.r_[self.y,-self.y,self.eta])
    def integer(self,lamb):
        assert abs(lamb).max()<10000
        return np.rint(lamb*S).astype(np.int64)
    def signed(self,result):
        a=result.ineqlin.marginals
        return self.integer(a[:self.m]-a[self.m:2*self.m])
    def evaluate(self,x,z,c):
        y=int(z@self.y)-self.eta*int(abs(z).max())
        return y+self.N*int((S*c-z@x).min())
    def promote(self):
        marks=[]
        for k in range(1,8):
            idx=CODE[DEG<=k]
            x=self.x[:,idx]
            f=form(x,self.N,False)
            res=linprog(np.r_[np.zeros(len(idx)),np.ones(self.m)],b_ub=np.r_[self.y,-self.y],**f)
            assert res.success
            if res.fun>self.eta+1e-6:
                lam=self.signed(res)
                proof=self.evaluate(x,lam,0)
                assert proof>0
                marks.append(dict(order=k,strict_gap_num=proof,weights=lam.tolist()))
                continue
            # The solver picks an extremal feasible histogram. Check it before writing.
            h=np.zeros(M)
            h[idx]=res.x[:len(idx)]
            assert h.min()>-1e-7 and abs(h.sum()-self.N)<1e-6
            assert abs(self.x@h-self.y).sum()<=self.eta+1e-6
            return k,h,marks
        return None,None,marks
    def lower(self,c):
        # The certificate only trusts an integer residual inequality, not the LP optimum.
        if self.eta:
            v=linprog(np.r_[c,np.zeros(self.m)],**self.robust)
            assert v.success
            z=self.signed(v)
        else:
            v=linprog(c,**self.eq)
            assert v.success
            z=self.integer(v.eqlin.marginals[1:])
        return int(-((-self.evaluate(self.x,z,c))//S)),z
    def bounds(self,queries):
        limits=[]
        duals=[]
        for q in queries:
            lo,r=self.lower(INC[q])
            neg,s=self.lower(-INC[q])
            assert lo<=-neg
            limits.append([max(0,lo),min(self.N,-neg)])
            duals.append([r,s])
        return np.array(limits),np.array(duals)
def inclex(count,obs):
    terms={}
    for q in PROBES:
        if q in obs and all(t in terms for t in PROBES if t!=q and t&q==t):
            terms[q]=obs[q]-sum(v for t,v in terms.items() if t&q==t)
    out={}
    for order in [1,2,3]:
        if all(q in terms for q in PROBES if q.bit_count()<=order):
            raw=np.array([sum(c for q,c in terms.items() if q.bit_count()<=order and q&j==q) for j in HOLD])
            out['order'+str(order)]=raw
            out['clip'+str(order)]=raw.clip(0,count)
    if 'order1' in out:
        low=np.array([max([obs[1<<i] for i in range(7) if (j>>i)&1]) for j in HOLD])
        out['max']=low
        available=[q for q in PROBES if q in obs and q.bit_count()==3]
        if available:
            # Residual on each of these triples is independent at order three.
            residual={q:obs[q]-sum(obs[1<<i] for i in range(7) if (q>>i)&1) for q in available}
            t=max(available,key=lambda q:(abs(residual[q]),-q))
            out['one_trigger']=np.array([v+residual[t]*int(t&j==t) for j,v in zip(HOLD,out['order1'])])
    return out

class Physical:
    def __init__(self):
        d,L=1024,24
        k=3*M
        a=np.zeros((k,27),'f4')
        a[np.arange(k),np.arange(k)//M]=.8*math.sqrt(1/d+1e-6)
        h=np.zeros_like(a)
        binary=(CODE[:,None]>>np.arange(7))&1
        h[:,20:27]=np.tile(binary,(3,1))*math.log(8192)*math.sqrt(7/d+1e-6)
        bias=np.tile((DEG-1)*math.log(8192),3).astype('f4')
        layout=(a,h,bias,np.full(k,math.log(.30/.65),'f4'),np.float32(1/math.sqrt(L)))
        B,G,self.s=physical(layout,d,*events(3))
        assert np.array_equal(B,np.repeat(B[:,::M],M,axis=1))
        assert np.array_equal(G,np.tile(G[:,:M],(1,3)))
        self.u=B[:,::M].astype(float)
        self.g=G[:,:M].astype(float)
        self.A=np.linalg.inv(self.u)/float(self.s)
        self.features=B[:,None,:]*G[None,:,:]
        self.w=np.zeros((3,M),'<f4')
    def encode(self,i,h):
        # Each bank is stored as the contribution of one year and can be added.
        return (self.A[:,i,None]*h[None,:]).astype('<f4')
    def score(self,w):
        return self.s*(self.features@w.ravel())
    def decode(self,w):
        return self.s*(self.u@w)
