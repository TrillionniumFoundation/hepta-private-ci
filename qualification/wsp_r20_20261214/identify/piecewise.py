"""Bound simultaneous policy contrasts on a single settlement tape, with exact rationals."""
from fractions import Fraction as R
from itertools import combinations
from math import lcm, gcd
import numpy as np

G=R(15,16)
FEES=[R(0),R(1,10),R(1,4),R(1,2)]
def clip(v,lo=-4,hi=4):return min(hi,max(lo,v))

def canonical(v):
    den=lcm(*(x.denominator for x in v))
    ints=tuple(int(x*den) for x in v)
    f=gcd(*ints)
    assert f>0
    a=tuple(x//f for x in ints)
    return max(a,tuple(-x for x in a))

def setup(paths,marks,fee):
    # Unknown coordinates are net directional payoffs without any bound on price movement.
    # Two signs share movement and spread, hence y+ + y- <= -2 fee.
    # +/- 9 suffices for U because all next utilities lie in [-4,4].
    ids={(i,int(s)) for i,((m,c),actions) in enumerate(zip(marks,paths.T))
           if not np.isfinite(m) for s in set(actions) if s}
    assert np.array_equal(np.isnan(marks[:,0]),np.isnan(marks[:,1]))
    assert np.all(marks[np.isfinite(marks[:,1]),1]>=0)
    var={k:j+1 for j,k in enumerate(sorted(ids))}
    n=len(var)
    A=set()
    constraints=[]
    for (i,s),j in var.items():
        line=[0]*(n+1)
        line[j]=1
        for ct in (9,-9):
            line[0]=ct
            A.add(canonical(line))
        if s==1 and (i,-1) in var:
            line[var[i,-1]]=1
            line[0]=2*fee
            A.add(canonical(line))
            constraints.append(tuple(line))
    # Fold each known run before a missing mark into the clipping rule at that mark.
    sequences=[]
    for path in paths:
        current=[0,1,-4,4]
        seq=[]
        for i,a in enumerate(path):
            t,g,lo,hi=current
            key=i,int(a)
            if key in var:
                seq.append((t,g,clip(t-4*g,lo,hi),clip(t+4*g,lo,hi),var[key]))
                current=[0,1,-4,4]
            else:
                m,c=marks[i]
                pay=(int(a)*R(float(m))-R(float(c))-fee if a else 0)
                current=[t+g*pay,g*G,clip(t-4*g,lo,hi),clip(t+4*g,lo,hi)]
        t,g,lo,hi=current
        x=clip(t,lo,hi)
        prev={(x,)+(0,)*n}
        for t,g,lo,hi,j in reversed(seq):
            nxt={(lo,)+(0,)*n,(hi,)+(0,)*n}
            if lo<hi:
                for v in prev:
                    w=[g*G*r for r in v]
                    w[0]+=t
                    w[j]+=g
                    rad=9*sum(abs(u) for u in w[1:])
                    if w[0]+rad>lo and w[0]-rad<hi:nxt.add(tuple(w))
                    for bound in [lo,hi]:
                        if abs(w[0]-bound)<=rad:
                            A.add(canonical((w[0]-bound,)+tuple(w[1:])))
            prev=nxt
        sequences.append((x,seq))
    return sorted(A),constraints,sequences,var

def vertices(A,C,d):
    # Intersection of each independent d-tuple, using integer elimination.
    seen=set()
    def loop(lines,k):
        if not k:
            yield {}
            return
        for b,v in enumerate(lines[:len(lines)-k+1]):
            i=next(j for j,r in enumerate(v) if j and r)
            new=[]
            for w in lines[b+1:]:
                h=w
                if w[i]:
                    h=tuple(r*v[i]-s*w[i] for r,s in zip(w,v))
                    if not any(h[1:]): continue
                new.append(h)
            if len(new)<k-1:continue
            for tail in loop(new,k-1):
                z=R(-v[0]-sum(v[j]*x for j,x in tail.items() if v[j]),v[i])
                if abs(z)<=9: yield {i:z,**tail}
    for point in loop(A,d):
        x=tuple(point[j+1] for j in range(d))
        if x in seen:continue
        if any(r[0]+sum(b*a for b,a in zip(r[1:],x))>0 for r in C):continue
        seen.add(x)
        yield x

def evaluate(sequences,x):
    out=[]
    for y,seq in sequences:
        for t,g,lo,hi,j in reversed(seq):
            y=clip(t+g*(x[j-1]+G*y),lo,hi)
        out.append(y)
    return out

def direct(paths,marks,fee,x,var):
    out=[]
    for path in paths:
        u=0
        for i in reversed(range(len(path))):
            s=int(path[i])
            m,p=marks[i]
            if (i,s) in var:r=x[var[i,s]-1]
            elif s:r=s*R(float(m))-R(float(p))-fee
            else:r=0
            u=clip(r+G*u)
        out.append(u)
    return out
