"""Exact integer editing of one nonnegative channel per candidate. No optimizer dependency."""
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
import math

Q=65536
def ratio(x):return Fraction.from_float(float(x))
def ceil(n,d):return -((-n)//d)


@dataclass(frozen=True)
class Profile:
    # Features are the stored binary64 numbers, before the new gain is applied.
    base:tuple
    strength:tuple
    channel:tuple
    def __post_init__(self):
        if not len(self.base)==len(self.strength)==len(self.channel)>0:raise ValueError('shape')
        if not all(math.isfinite(v) and abs(v)<=2**24 for v in self.base):raise ValueError('prior range')
        if not all(math.isfinite(v) and 0<=v<=4 for v in self.strength):raise ValueError('event range')
        if not all(type(c) is int and c>=0 for c in self.channel):raise ValueError('index')
    def scores(self,gains,mode='real'):
        if max(self.channel)>=len(gains) or any(type(g) is not int or not 0<=g<=Q for g in gains):
            raise ValueError('gain')
        out=[]
        for x,y,c in zip(self.base,self.strength,self.channel):
            g=gains[c]
            if mode=='real':s=ratio(x)+ratio(y)*g/Q
            elif mode=='float':s=float(x)+float(y)*(g/Q)
            elif mode in ('q32','q16'):
                units=round(ratio(x)*Q)*Q+round(ratio(y)*Q)*g
                if mode=='q32':s=units
                else:s=round(Fraction(units,Q))
            else:raise ValueError('mode')
            out.append(s)
        return out
    def winner(self,gains,mode='real'):
        s=self.scores(gains,mode)
        return max(range(len(s)),key=s.__getitem__)
    def grouped(self,group):
        return Profile(self.base,self.strength,tuple(group[c] for c in self.channel))


def inequalities(obligations,dim,pad=0):
    """Each row means a*g[i]-b*g[j]>=h. pad is in output-score Q16 units."""
    if type(dim) is not int or dim<1 or type(pad) is not int or pad<0:raise ValueError('dimensions')
    for row,w in obligations:
        if type(w) is not int or not 0<=w<len(row.base) or max(row.channel)>=dim:raise ValueError('target')
        for t in range(len(row.base)):
            if t==w:continue
            a,b=ratio(row.strength[w]),ratio(row.strength[t])
            rhs=(ratio(row.base[t])-ratio(row.base[w]))*Q+pad
            # All denominators are powers of two. Convert strict > to integer >= plus one.
            m=max(a.denominator,b.denominator,rhs.denominator)
            yield row.channel[w],row.channel[t],int(a*m),int(b*m),int(rhs*m)+int(t<w)


def feasible(rows,boxes):
    """Least feasible vector by monotone lower-bound propagation, or None."""
    lo=[a for a,_ in boxes]
    hi=[b for _,b in boxes]
    if any(type(x) is not int or not 0<=x<=Q for x in lo+hi):raise ValueError('bounds')
    adj=[[] for _ in boxes]
    for i,j,a,b,h in rows:
        if min(a,b)<0:raise ValueError('coefficients')
        if i==j or a==0 or b==0:
            c=a-b
            if c>0:lo[i]=max(lo[i],ceil(h,c))
            elif c<0:hi[j]=min(hi[j],(-h)//(-c))
            elif h>0:return None
        else:adj[j].append((i,a,b,h))
    if any(a>b for a,b in zip(lo,hi)):return None
    queue=deque(range(len(boxes)))
    while queue:
        j=queue.popleft()
        for i,a,b,h in adj[j]:
            x=ceil(h+b*lo[j],a)
            if x<=lo[i]:continue
            if x>hi[i]:return None
            lo[i]=x
            queue.append(i)
    if any(a*lo[i]-b*lo[j]<h for i,j,a,b,h in rows):raise ArithmeticError('certificate')
    return tuple(lo)


def edit(obligations,origin,pad=0):
    """Minimize maximum edit, then coordinatewise absolute changes in index order."""
    if not origin or any(type(g) is not int or not 0<=g<=Q for g in origin):raise ValueError('origin')
    n=len(origin)
    rows=tuple(inequalities(obligations,n,pad))
    def at(radii):
        return feasible(rows,[(max(0,x-r),min(Q,x+r)) for x,r in zip(origin,radii)])
    if at([Q]*n) is None:return None
    radii=[Q]*n
    for j in range(-1,n):
        low=-1
        high=max(radii) if j<0 else radii[j]
        while high-low>1:
            r=(high+low)//2
            test=([r]*n if j<0 else radii[:j]+[r]+radii[j+1:])
            if at(test) is None:low=r
            else:high=r
        if j<0:radii=[high]*n
        else:radii[j]=high
    candidate=at(radii)
    if candidate is None:raise ArithmeticError('inconsistent solve')
    return candidate
