"""Floating separation proposals on tangent and chord envelopes. No proof decisions."""
from access import *
from scipy.optimize import nnls

def dual(A,b):
    ids=[]
    x=np.zeros(A.shape[1])
    best=(0.,x,[])
    for it in range(220):
        r=b-A@x
        j=int(r.argmax())
        if r[j]<1.e-8 or j in ids:
            return best
        ids.append(j)
        active=A[ids]
        G=active@active.T
        G[np.diag_indices_from(G)]+=2.e-9
        try:
            L=np.linalg.cholesky(G)
            y=nnls(L.T,np.linalg.solve(L,b[ids]),maxiter=600)[0]
        except (RuntimeError,np.linalg.LinAlgError):
            return best
        x=y@active
        v=y@b[ids]
        q=v/np.linalg.norm(x)
        if q>best[0]:
            best=(q,x.copy(),[(k,u) for k,u in zip(ids,y) if u>1.e-15])
        if q>R+.002:return best
        if len(ids)>25 and np.count_nonzero(y)<.65*len(ids):
            ids=[j for j,p in zip(ids,y) if p>1.e-15]
    return best

class Matrix:
    def __init__(self,B,ids):
        self.A,self.b,self.H,self.z,self.c,self.term=concat(B,ids)
        self.cross=np.abs(self.c)==2
        self.rows=np.linalg.norm(self.H,axis=1)
        self.s=np.sign(self.c)
    def support(self,x,r):
        raw=self.z+self.H@x[147:]
        val=np.maximum(self.s*raw,0.)
        u=np.tanh(.5*val)
        slope=.5*(1-u*u)
        const=u-val*slope
        active=self.term
        # Positive half-line per competitor. Use zero on an entirely negative half.
        h=-self.s*raw
        low=np.maximum(0.,h-r*self.rows)
        high=np.maximum(0.,h+r*self.rows)
        dl=np.tanh(.5*low)
        dh=np.tanh(.5*high)
        chord=(dh-dl)/np.maximum(1.e-13,high-low)
        intercept=dl-low*chord
        m=np.where(active,self.s*slope,self.s*chord)
        v=np.where(active,const,-intercept)
        m=np.where(self.cross,self.s,m)
        v=np.where((self.c==0)|self.cross,0.,v)
        A=np.column_stack((self.A,m[:,None]*self.H))
        rhs=self.b-self.A@x[:147]-m*raw-v
        return A,rhs
