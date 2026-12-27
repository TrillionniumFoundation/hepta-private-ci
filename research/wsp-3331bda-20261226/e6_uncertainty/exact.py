"""Finite-distribution robust admission, exact integer hinges and line envelope."""
from bisect import bisect_right
from collections import Counter
from fractions import Fraction as F
from math import lcm

Q=1<<64                    # probability & expected action counts
U=1<<72                    # reward dyadic units
S=10**12                   # display quantum
Z=F(0)
ONE=F(1)


def check(ok,msg):
    if not ok:
        raise ValueError(msg)

def floor(x,m=S):
    return x.numerator*m//x.denominator

def ceil(x,m=S):
    return -floor(-x,m)

def box(lo,hi):
    check(lo<=hi,'inverted interval')
    return [floor(lo),ceil(hi)]

def unit(i,n):
    return tuple(F(int(k==i)) for k in range(n))

def grid(x):
    u=floor(x,U)
    check(F(u,U)==x,'reward grid')
    return u

class Bucket:
    """Exact charges. Each per-world mass rounded down before accumulation."""
    def __init__(self):
        self.hist=Counter()
        self.n=self.calls=self.fee=self.hit=self.read=self.repair=0
    def put(self,dist,sums):
        check(sum(dist.values())==1 and all(v>=0 for v in dist.values()),'pmf')
        check(1<=sums[0]<=7 and min(sums)>=0,'statistics')
        self.n+=1
        self.hist.update({grid(r):floor(p,Q) for r,p in dist.items() if p})
        self.calls+=ceil(sums[0],Q)
        self.fee+=ceil(sums[1],Q)
        self.hit+=ceil(sums[2],Q)
        self.read+=ceil(sums[3],Q)
        self.repair+=ceil(sums[4],Q)
        return self
    def append(self,b):
        self.hist.update(b.hist)
        for k in ('n','calls','fee','hit','read','repair'):
            setattr(self,k,getattr(self,k)+getattr(b,k))
        return self
    def law(self):
        return Law(self)

class Law:
    """Lower distribution and a uniform, pre-optimization upper error."""
    def __init__(self,b):
        self.total=b.n*Q
        h=b.hist.copy()
        missing=self.total-sum(h.values())
        check(h and 0<=missing<self.total,'invalid floor')
        h[min(h)]+=missing
        self.items=sorted(h.items())
        span=F(max(h)-min(h),U)
        self.error=6*span*F(missing,self.total)+F(1,100*Q)
        self.mean=sum(r*w for r,w in self.items)
        self.calls=b.calls
        self.extras=[F(x,self.total) for x in (b.calls,b.fee,b.hit,b.read,b.repair)]
        s=0
        for r,w in self.items:
            s+=w
            if 20*s>=self.total:
                self.quantile=r
                break

    def hinge(self,knots):
        """100*U*total times the affine function of the environment law."""
        m=v=i=0
        for k in knots:
            while i<len(self.items) and self.items[i][0]<=k:
                r,w=self.items[i]
                v+=r*w
                m+=w
                i+=1
            yield 100*self.mean-U*self.calls+25*k*self.total-500*(k*m-v)

class Curve:
    """Upper envelope of lines with integer intercept and slope."""
    def __init__(self,lines,den=1):
        check(den>0,'scale')
        h=[]
        for slope,base in sorted(set(lines)):
            if h and h[-1][1]==slope:
                h.pop()
            while h:
                x0,prev,old=h[-1]
                x=F(old-base,slope-prev)
                if x>x0:
                    break
                h.pop()
            h.append((x if h else Z,slope,base))
        h=[item for item in h if item[0]<1]
        check(h and h[0][0]==0,'empty curve')
        self.starts=tuple(x for x,_,_ in h)
        self.knots=self.starts+(ONE,)
        self.lines=tuple((a,b) for _,a,b in h)
        self.den=den

    def __call__(self,x):
        check(0<=x<=1 and isinstance(x,(int,F)),'p')
        a,b=self.lines[bisect_right(self.starts,x)-1]
        return F(a*x+b,self.den)

    def worst(self,base):
        # Candidate affine, baseline convex between our own consecutive knots.
        return min((self(p)-base(p),p) for p in self.knots)

    def chord_loss(self):
        a,b=self(0),self(1)
        return max(((1-p)*a+p*b-self(p),p) for p in self.knots)

ZERO=Curve([(0,0)])

def simple(beta):
    check(len(beta)>0 and min(beta)>=0 and sum(beta)==1,'simplex')
    check(all(isinstance(v,(int,F)) for v in beta),'probability encoding')
    den=lcm(*(v.denominator for v in beta))
    return den,[(i,v.numerator*(den//v.denominator)) for i,v in enumerate(beta) if v]

class Table:
    def __init__(self,laws):
        self.n=len(laws)
        self.laws=laws
        all_laws=[law for pair in laws for law in pair]
        check(all(len(p)==2 for p in laws) and len({l.total for l in all_laws})==1,'pool sizes')
        lo=min(l.quantile for l in all_laws)
        hi=max(l.quantile for l in all_laws)
        self.support=sorted({x for l in all_laws for x,w in l.items if lo<=x<=hi})
        self.scale=100*U*all_laws[0].total
        self.rows=[]
        for l,r in laws:
            self.rows.append(list(zip(l.hinge(self.support),r.hinge(self.support),strict=True)))
        self.error=max(x.error for x in all_laws)
        self.cache={}
    def curve(self,beta):
        if beta in self.cache:
            return self.cache[beta]
        check(len(beta)==self.n,'strategy dimension')
        d,terms=simple(beta)
        pairs=[]
        for k in range(len(self.support)):
            a=b=0
            for i,v in terms:
                x,y=self.rows[i][k]
                a+=v*x
                b+=v*y
            pairs.append((b-a,a))
        curve=Curve(pairs,d*self.scale)
        self.cache[beta]=curve
        return curve

    def pure(self,i):
        return self.curve(unit(i,self.n))

    def extras(self,beta):
        return [[float(sum(w*self.laws[j][i].extras[k] for j,w in enumerate(beta)))
                 for k in range(5)] for i in (0,1)]

def argmin_box(curve,base,error):
    # Enclose every raw minimizer. Exact on each affine piece, then take hull.
    v,p=curve.worst(base)
    ceiling=v+(error if base is ZERO else 2*error)
    pts=sorted(set(curve.knots+base.knots))
    left=right=p
    for a,b in zip(pts,pts[1:]):
        y,z=curve(a)-base(a),curve(b)-base(b)
        if min(y,z)>ceiling:
            continue
        if y>ceiling:
            a=a+(b-a)*(y-ceiling)/(y-z)
        elif z>ceiling:
            b=a+(b-a)*(ceiling-y)/(z-y)
        left,right=min(left,a),max(right,b)
    return box(left,right)

def gap_box(curve,base,error):
    # Both curves are lower envelopes of their unrounded objectives in the
    # pointwise error sense. At every p, -eps <= gap error <= eps.
    value,p=curve.worst(base)
    if curve is base:
        return dict(box=[0,0],p='0',p_enclosure=[0,S],admit='equal')
    return dict(box=box(value-error,value+error),p=str(p),p_enclosure=argmin_box(curve,base,error),
                admit='yes' if value>error else 'no' if value<-error else 'unresolved')
