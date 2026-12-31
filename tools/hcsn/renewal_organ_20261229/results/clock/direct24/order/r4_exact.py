"""Small streaming observer, compiled from four hypothetical laws without data."""
from collections import defaultdict
from functools import lru_cache
from fractions import Fraction as F
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
LAWS=(('static',64,13,0,()),('markov',64,16,1,()),('forced',64,16,0,(48,)),
      ('long',128,12,0,()),('rapid',64,16,2,()),('double',96,16,0,(32,80)))
MIX=(16,448,1,4)
H=160
DEN=H**64
D=1<<40
Q=1<<60
def affine():
    q=json.loads((HERE/'r4_affine.json').read_text())[0]
    assert q[0]==[a[::-1]for a in q[2]]
    assert all(a[0]==a[1]for a in q[1])
    mats=[]
    for s in (0,2,1):
        m=[[0]*5 for _ in range(5)]
        for j in (0,1):
            d,g,b,a,c=[F(v[j])for v in q[s]]
            assert 0<=d+g+b<=1 and 0<=a+c<=1 and d+g<=F(971,1000) and a<=F(971,1000)
            i=2*j;m[i][i],m[i][i+1],m[i][4]=d,g,b
            m[i+1][i+1],m[i+1][4]=a,c
        m[4][4]=1
        assert min(min(row)for row in m)>=0
        mats.append(m)
    # U=B+A. Interval entry and invariance established with exact fractions.
    def step(box):
        x,y,z,w=box
        A=[];U=[]
        for m in mats[:2]:
            for i in (0,2):
                d,g,b=m[i][i],m[i][i+1],m[i][4]
                a,c=m[i+1][i+1],m[i+1][4]
                for v in (x,y):
                    A.append(a*v+c)
                    for u in (z,w):U.append(d*u+(g+a-d)*v+b+c)
        return min(A),max(A),min(U),max(U)
    box=(F(1,2),F(1,2),F(1),F(1))
    for _ in range(16):box=step(box)
    region=tuple(F(i,256) for i in (151,209,249,263))
    for a,b,u,w in (box,step(region)):
        assert region[0]<=a<=b<=region[1]and region[2]<=u<=w<=region[3]
    return [[[int(v*Q)for v in a]for a in m]for m in mats]
T=affine()

def trunc(x):return x//Q if x>=0 else -((-x)//Q)
def back(w,s):
    a,b,c,d,e=w
    M=T[s]
    return (trunc(a*M[0][0]),trunc(a*M[0][1]+b*M[1][1]),
            trunc(c*M[2][2]),trunc(c*M[2][3]+d*M[3][3]),
            e+trunc(a*M[0][4]+b*M[1][4]+c*M[2][4]+d*M[3][4]))
def decide(w):
    a,b,c,d,e=w
    t=256*e+76*(a+c)+180*(b+d)
    r=7*(abs(a)+abs(c))+29*(abs(b-a)+abs(d-c))+(D>>16)
    return (t>r)-(t< -r)
@lru_cache(1)
def boxes():
    a=[back((D,0,-D,0,0),2)]
    for _ in range(16):
        a=[back(w,s)for s in (0,1)for w in a]
    v=[decide(w)for w in a]
    assert all(i==-j for i,j in zip(v,v[::-1]))
    return v,{i:w for i,w in enumerate(a)if not v[i]}

def advance(z,s,p,h):
    a,b=z
    return (((8-h)*a+h*b)*(p if not s else 20-p),
            (h*a+(8-h)*b)*(p if s else 20-p))
def prefix(law,remaining=0):
    _,n,p,h,sw=law
    a={(0,0,0):(1,1)}
    for t in range(48-remaining):
        b={}
        d=8 if t in sw else h if t else 0
        for (k,r,last),w in a.items():
            for s in (0,1):
                key=(k+s,r+int(bool(t)and last!=s),s)
                x,y=advance(w,s,p,d)
                u,v=b.get(key,(0,0))
                b[key]=(u+x,v+y)
        a=b
    if remaining:return a
    out={}
    for (k,r,last),(x,y)in a.items():
        u,v=out.get((k,r),(0,0));out[k,r]=(u+x,v+y)
    assert sum(x+y for x,y in out.values())==2*H**48
    return out

def suffix(law):
    _,n,p,h,sw=law
    assert n==64 or (not h and not any(48<=j<n-16 for j in sw))
    cls,_=boxes()
    out=({}, {})
    def go(t,w,a,b):
        if t==n:
            c=cls[w]
            if c<0:return
            d=out[int(c==0)]
            key=(w.bit_count(),w&7)
            z=d.setdefault(key,[0]*4)
            z[0]+=a[0];z[1]+=a[1];z[2]+=b[0];z[3]+=b[1]
            return
        k=8 if t in sw else h
        for s in (0,1):
            go(t+1,2*w+s,advance(a,s,p,k),advance(b,s,p,k))
    go(n-16,0,(1,0),(0,1))
    assert 2*sum(map(sum,out[0].values()))+sum(map(sum,out[1].values()))==2*H**16
    return out
def certificate(law):
    return prefix(law),*suffix(law)

def contribution(u,v):
    x,y=u;a,b,c,d=v
    return x*a+y*c,x*b+y*d
def combine(L,mix=MIX):
    pools=[L[j]for j in (0,1,2,4)]
    A=sorted(pools[0][0])
    B=sorted(pools[0][1])
    for P,G,U in pools:
        assert A==sorted(P)and B==sorted(G)
    edits=set()
    for a in A:
        u=[(P[a][0]*w,P[a][1]*w) for (P,G,U),w in zip(pools,mix)]
        for b in B:
            score=0
            for (x,y),(_,g,_) in zip(u,pools):
                i,j,k,l=g[b];score+=x*(i-j)+y*(k-l)
            if score>0:edits.add((a,b))
    return edits

def degree(law,cells,edits):
    P,G,U=cells
    n=law[1]
    def gate(a,b):return (a,b)in edits if n==64 else a[0]<=20 and b[0]<=8
    total=[0,0];r=[0,0];e=[0,0]
    for a,p in P.items():
        for b,g in G.items():
            x,y=contribution(p,g)
            total[0]+=x;total[1]+=y
            if gate(a,b):
                r[0]+=x;r[1]+=y
        for b,g in U.items():
            if gate(a,b):
                x,y=contribution(p,g);e[0]+=x;e[1]+=y
    R,L=r;u,v=e
    return dict(net=(F(R-L-v,DEN),F(R+u-L,DEN)),
        conditional=(F(L,DEN-total[0]),F(L+v,total[1])),
        damage=(F(L,DEN),F(L+v,DEN)),repair=(F(R,DEN),F(R+u,DEN)),
        old=(F(total[1],DEN),F(DEN-total[0],DEN)),
        unresolved=F(DEN-sum(total),DEN),extra=[F(u,DEN),F(v,DEN)])

def refinements(law,width=4):
    # Only proof of how the guard behaves on ambiguous suffixes. No extra live state.
    name,n,p,h,sw=law
    assert n==64 and width in (3,4,5,6)
    initial=prefix(law,width)
    _,ambig=boxes()
    P=[]
    for e in range(1<<width):
        later={}
        for (k,r,last),(u,v)in initial.items():
            for t in range(width-1,-1,-1):
                s=(e>>t)&1
                k+=s;r+=int(last!=s);last=s
                u,v=advance((u,v),s,p,h)
            a,b=later.get((k,r),(0,0))
            later[k,r]=u+a,v+b
        G,U={},{}
        for w,row in ambig.items():
            for t in range(width):row=back(row,(e>>t)&1)
            d=decide(row)
            if d<0:continue
            y=G if d else U
            key=w.bit_count(),w&7
            a,b=(1,0),(0,1)
            for t in range(15,-1,-1):
                s=(w>>t)&1
                hazard=8 if 63-t in sw else h
                a=advance(a,s,p,hazard);b=advance(b,s,p,hazard)
            v=y.setdefault(key,[0]*4)
            v[0]+=a[0];v[1]+=a[1];v[2]+=b[0];v[3]+=b[1]
        P.append((later,G,U))
    assert sum(a+b for q,_,_ in P for a,b in q.values())==2*H**48
    return P

def refined(cells,extra,edits):
    total=[0,0];r=[0,0];e=[0,0]
    for i,(P,G,U)in enumerate([cells]+extra):
        for a,p in P.items():
            for b,g in G.items():
                x,y=contribution(p,g)
                total[0]+=x;total[1]+=y
                if (a,b)in edits:r[0]+=x;r[1]+=y
            for b,g in U.items():
                x,y=contribution(p,g)
                if i and (a,b) in edits:
                    e[0]+=x;e[1]+=y
    R,L=r;u,v=e
    return dict(net=(F(R-L-v,DEN),F(R+u-L,DEN)),
        conditional=(F(L,DEN-total[0]),F(L+v,total[1])),
        damage=(F(L,DEN),F(L+v,DEN)),repair=(F(R,DEN),F(R+u,DEN)),
        old=(F(total[1],DEN),F(DEN-total[0],DEN)),
        unresolved=F(DEN-sum(total),DEN),extra=[F(u,DEN),F(v,DEN)])

def dual_proof(cells,proof):
    # Arbitrary randomized remapping after dropping change count; ambiguity grants an oracle.
    parts=[]
    for i in (0,1):
        P,G,U=cells[i]
        marginal={}
        for (k,d),(a,b)in P.items():
            u,v=marginal.get(k,(0,0));marginal[k]=(u+a,v+b)
        data={}
        base_wrong=0
        for k,v in marginal.items():
            for q,x in G.items():
                a,b=contribution(v,x)
                data[k,q]=a-b
                base_wrong+=a
        gift=1-proof[i]['old'][0]-F(base_wrong,DEN)
        assert gift>=0
        parts.append((data,gift))
    result={}
    for h in (8,9,10,11,12,13,14):
        (a,c),(b,d)=parts
        bound=F(sum(max(0,x+h*b[j])for j,x in a.items()),DEN)
        result[h]=(bound,bound+c+h*d)
    return result
