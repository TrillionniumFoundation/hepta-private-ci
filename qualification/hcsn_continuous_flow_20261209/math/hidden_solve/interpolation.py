"""Interval bounds for real q in [0,1] with the binary scalar inputs and stored cubic coefficients.

No autograd, NumPy transcendental implementation or compiler accuracy is
assumed by the analytic interpolation bound. Printed bounds condition on
mpmath interval operations. Roundoff of logistic evaluation is separate.
"""
from pathlib import Path
import sys,hashlib,json,math
import mpmath as mp
import numpy as np
from .table import approximate,N
from .deploy import Lean
from .run import here,digest

iv=mp.iv
iv.dps=36
I=iv.mpf
def to_iv(v):
    a,b=float(v).as_integer_ratio()
    return I(a)/b
def up(z):return math.nextafter(float(z.b),math.inf)
def down(z):return math.nextafter(float(z.a),-math.inf)
def mx(z):return up(abs(z))

class Jet:
    """Ordinary Taylor coefficients through order 4 with interval enclosure."""
    def __init__(self,t):
        self.t=t
        self.n=len(t)
    def copy_constant(self,v):return Jet([I(v)]+[I(0)]*(self.n-1))
    def match(self,v):return v if isinstance(v,Jet) else self.copy_constant(v)
    def __add__(self,other):
        s=self.match(other)
        return Jet([a+b for a,b in zip(self.t,s.t)])
    __radd__=__add__
    def __neg__(self):return Jet([-a for a in self.t])
    def __sub__(self,s):return self+-self.match(s)
    def __rsub__(self,s):return -self+s
    def __mul__(self,other):
        s=self.match(other)
        return Jet([sum(self.t[j]*s.t[i-j] for j in range(i+1)) for i in range(min(self.n,s.n))])
    __rmul__=__mul__
    def recip(self):
        u=self.t
        if 0 in u[0]:raise ArithmeticError('interval pole')
        z=[1/u[0]]
        for i in range(1,len(u)):
            z.append(-z[0]*sum(u[k]*z[i-k] for k in range(1,i+1)))
        return Jet(z)
    def __truediv__(self,s):return self*self.match(s).recip()
    def exp(self):
        u=self.t
        e=[iv.exp(u[0])]
        for i in range(1,len(u)):
            e.append(sum(k*u[k]*e[i-k] for k in range(1,i+1))/i)
        return Jet(e)
    def derivative(self):return Jet([i*x for i,x in enumerate(self.t) if i])

def evaluate(A,c0,n):
    c=Jet([c0,I(1)]+[I(0)]*(n-1))
    f=(c*1.5).exp()
    rho=(1-f*A.T)
    z=((c*2.5).exp()-1)*A.b/1.5+((c*3.5).exp()-1)*(2*A.D)/1.5
    K=(c.exp()-1)*(-2.5*A.b/1.5)+((c*2).exp()-1)*(-3.5*A.D/1.5)+z*A.T+A.K0
    v=(K-A.L)/A.d
    u=((z*A.h+A.E)*A.s-(f/rho)*(A.h*A.t))*.25
    q=v/(v+(1-v)*u.exp())
    h=((c-A.cut).exp()-1)*A.mid
    def derivatives(t):
        r=[t.t[0]]
        for _ in range(n):
            t=t.derivative()/q.derivative()
            r.append(t.t[0])
        return r
    return q.t[0],q.t[1],derivatives(h),derivatives(v)

class Constants:
    def __init__(self,f):
        fields=dict(K0=f.k0,T=f.T,L=f.L,d=f.d,b=f.b,D=f.D,h=f.h.item(),E=f.e.item(),
                    s=f.s,t=f.t,cut=f.cut,mid=f.mid)
        self.raw=fields
        for k,v in fields.items():setattr(self,k,to_iv(v))

def bounds():
    f=Lean()
    H,V,C=approximate(f)
    a=Constants(f)
    left=to_iv(-.016-1e-9);right=to_iv(-.004+1e-9)
    ql=evaluate(a,left,1)[0]
    qr=evaluate(a,right,1)[0]
    assert down(ql)>1 and up(qr)<0
    pieces=64
    deriv=np.zeros((2,5))
    dq=0.
    for k in range(pieces):
        x=left+(right-left)*I([k,k+1])/pieces
        q,qp,h,v=evaluate(a,x,4)
        assert up(qp)<0
        dq=min(dq or 1e40,down(-qp))
        deriv=np.maximum(deriv,[[mx(z) for z in row] for row in (h,v)])
    eta=0.
    node=np.zeros((2,2))
    for j,c in enumerate(C):
        assert left<to_iv(c)<right
        q,_,h,v=evaluate(a,to_iv(c),1)
        discrepancy=abs(q-I(j)/N)
        eta=max(eta,up(discrepancy))
        for b,(vals,coeff) in enumerate(((h,H),(v,V))):
            endpoints=[]
            if j<N:
                endpoints.append((to_iv(coeff[j,0]),N*to_iv(coeff[j,1])))
            if j>0:
                p=[to_iv(t) for t in coeff[j-1]]
                endpoints.append((sum(p),N*(p[1]+2*p[2]+3*p[3])))
            for z,d in endpoints:
                for m,val in enumerate((z,d)):
                    err=abs(val-vals[m])+discrepancy*to_iv(deriv[b,m+1])
                    node[b,m]=max(node[b,m],up(err))
    records={}
    for i,(tag,table) in enumerate((('physical_centered',H),('normalized_cost',V))):
        analytic=to_iv(deriv[i,4])/(384*N**4)
        assembly=to_iv(node[i,0])+to_iv(node[i,1])/(4*N)
        # Conservative uniform bound for six rounded double operations at a given represented q.
        abs_total=max([up(sum(abs(to_iv(y)) for y in p)) for p in table])
        unit=I(1)/(2**53)
        horner=6*unit/(1-6*unit)*to_iv(abs_total)+64*I(2)**(-1022)
        records[tag]=dict(derivatives=deriv[i].tolist(),endpoint_errors=node[i].tolist(),
          hermite_analytic=up(analytic),node_and_coefficient=up(assembly),horner=up(horner),
          total_same_input=up(analytic+assembly+horner),coefficient_hash=hashlib.sha256(table.tobytes()).hexdigest())
    return dict(physical_constants=a.raw,interval_precision=iv.dps,mpmath=mp.__version__,pieces=pieces,
                points=N+1,grid_q_uncertainty=eta,minimum_abs_q_derivative=dq,results=records,
                script_sha256=digest(Path(__file__)),table_sha256=digest(here/'table.py'),
                scope='Frozen binary physical parameters and binary cubic coefficients. Input q in [0,1]. Separate logistic input error.')
if __name__=='__main__':
    result=bounds()
    print(json.dumps(result,indent=2))
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as f:json.dump(result,f,indent=2)

