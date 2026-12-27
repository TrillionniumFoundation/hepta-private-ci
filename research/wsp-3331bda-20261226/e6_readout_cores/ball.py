"""Tighten directional chords by certified projection onto smaller enclosing balls."""
from access import *
from exclusion import limits,lower,upper,C,dyadic
from math import isqrt

D=1<<43
WEIGHT=1<<40

def root(x):
    # Nonnegative square root rounded to an enclosing grid endpoint.
    assert x>=0
    k=isqrt((x.numerator*D*D)//x.denominator)
    return k if k*k*x.denominator==x.numerator*D*D else k+1

def line(y,j,z,ex):
    """Necessary comparator coefficients scaled by C. Relative to zero gap."""
    coeff=np.zeros(4,dtype=object)
    offset=0
    if 1<=y<=3:coeff[y-1]+=C
    if 1<=j<=3:coeff[j-1]-=C
    if y>=4:
        s=2*y-9
        if j>=4:
            # Winning against the opposite direction requires a nonnegative signed logit.
            coeff[3]=s*C
        else:
            u=max(F(0),s*z)
            lo,hi=limits(u)
            coeff[3]=s*upper(C*(1-lo*lo)/2)
            offset=upper(C*(hi-u*(1-hi*hi)/2))
    elif j>=4:
        s=2*j-9
        left=max(F(0),s*z-ex)
        right=max(F(0),s*z+ex)
        if right>0:
            l=limits(left)[0]
            h=limits(right)[0]
            m=lower(C*(h-l)/(right-left)) if right>left else 0
            b=lower(C*l-m*left)
            coeff[3]=-s*m
            offset=-b
    return coeff,offset

class Ball:
    def __init__(self,tasks):
        self.r=5*D//8
        self.center=np.zeros((4,49),dtype=object)
        self.parent,self.scale=dyadic(BASE_WORDS)
        if self.scale<D:
            self.parent*=D//self.scale
            self.scale=D
        assert self.scale%D==0
        self.rows=[]
        for i,t in enumerate(tasks):
            for y,valid,H,q,z in t.states:
                h,d=dyadic(H)
                assert {4,5}<=set(valid)
                for j in valid:
                    if y!=j:self.rows.append((i,y,j,h,d))
    def one(self,k):
        i,y,j,h,d=self.rows[k]
        words=self.parent+self.center*(self.scale//D)
        z=F(int(words[-1]@h),d*self.scale)
        eps=F(root(F(int(h@h)*self.r*self.r,d*d*D*D)),D)
        c,u=line(y,j,z,eps)
        a=np.outer(c,h)
        b=-int(np.sum(words*a))-u*d*self.scale
        return a,b,d
    def suggest(self):
        rows=[self.one(i) for i in range(len(self.rows))]
        A=np.stack([a.astype(float).ravel()/(C*d) for a,b,d in rows])
        b=np.array([float(F(z,C*d*self.scale)) for a,z,d in rows])
        x,m=solve(A,b,650)
        cap=np.max(m,initial=0.)
        if cap>10000.:
            m=m*(10000./cap)
        return [[int(i),int(round(WEIGHT*v))] for i,v in enumerate(m) if round(WEIGHT*v)>0]
    def cut(self,weights):
        assert len(weights)>0
        active=[]
        for i,w in weights:
            assert type(i) is int and 0<=i<len(self.rows) and type(w) is int and w>0
            row=self.one(i)
            active.append((*row,w))
        T=max(d for a,b,d,w in active)
        V=np.zeros(self.center.shape,dtype=object)
        rhs=0
        for a,b,d,w in active:
            V+=a*((T//d)*w)
            rhs+=b*((T//d)*w)
        unit=WEIGHT*T*C
        # Feasible y around the previous center satisfies <V/unit,y> >= rhs/(scale*unit).
        rr=F(self.r*self.r,D*D)+F(int(np.sum(V*V)),unit*unit)-F(2*rhs,self.scale*unit)
        if rr<0:
            return str(rr)
        # Round each coordinate downward, then pay 14 coordinate ulps in radius.
        self.r=root(rr)+14
        self.center+=(V*D)//unit
        return None

def prove(tasks,steps=None):
    cert=[]
    z=Ball(tasks)
    for it in range(14):
        if steps is not None and it>=len(steps):return None
        w=z.suggest() if steps is None else steps[it]['weights']
        if not w:return None
        old=z.r
        gap=z.cut(w)
        cert.append(dict(weights=w,old=old))
        if gap is not None:
            if steps is not None:assert len(cert)==len(steps)
            return dict(proof=cert,negative=gap)
        if z.r>=old-20:return None
    return None
