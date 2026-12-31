"""Reuse provably unreachable short-window codes for one shared long readout."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_live as live
import r8_adaptive as a
import r8_moment as m
import r7_core as c
from r7_core import need,out
def index(count,q):
    need(0<=count<=48 and 0<=q<=16,'count')
    # Short window has q_short=0, z!=0 here. Those addresses cannot be live.
    return (4*count+q//15)*272+1+q%15
IDX=[index(count,q)for count in range(49)for q in range(17)]
need(len(set(IDX))==833 and all(j%16 and j%272<16 for j in IDX),'disjoint')
def act(state,prior,w):
    base=live.act(state,prior,w)
    if state&live.TAG:return base
    count=(state>>8)&63
    q=state>>14
    if prior<0:count,q=48-count,16-q
    j=index(count,q)
    return -base if (w[j//8]>>(j%8))&1 else base
def table(W):
    B=c.bits(W)
    return [bool(B[j])^bool(i//17<=20 and i%17<=8)for i,j in enumerate(IDX)]
def joint(law,blocks):
    name,n,p,h,sw=law
    width=len(blocks)-1
    need(n-16>=48+width and h==0 and all(i<48 or i>=n-16 for i in sw),'bridge')
    # Aggregate extra observations before the final sixteen.
    T=[[[0]*4 for _ in range(4)]for _ in range(17)]
    cache={}
    def weight(j,k):return (8*p)**k*(8*(20-p))**(j-k)*c.r.H**(width-j)
    for j,rows in enumerate(blocks):
        weights=[weight(j,k)for k in range(j+1)]
        for e,w,z in rows:
            if w not in cache:cache[w]=a.joint.advance_word(w,n,p,h,sw)
            k=e.bit_count()
            (x,y),(u,v)=cache[w]
            t=T[w.bit_count()][z//2]
            t[0]+=weights[j-k]*x;t[1]+=weights[j-k]*y
            t[2]+=weights[k]*u;t[3]+=weights[k]*v
    P=[[0,0]for _ in range(49)]
    for (count,d),(x,y) in c.r.prefix(law).items():
        P[count][0]+=x;P[count][1]+=y
    Y=[];R=[];L=[];U=[];V=[]
    for prefix in P:
        for row in T:
            (b,e),(g,f),(j,k),(u,v)=[c.r.contribution(prefix,t)for t in row]
            Y.append((b,e,g,f))
            R.append(b+g+j);L.append(e+f+k);U.append(u);V.append(v)
    N=c.N*c.r.H**width
    seen=sum(map(sum,Y))
    need(seen<=sum(R)+sum(L)and 2*(N-sum(R)-sum(L))==sum(U)+sum(V),'mass')
    return Y,N-seen,N,(R,L,U,V)
def original(data,B):
    Y,u,N,_=data
    old=sum(x+t for x,y,z,t in Y)
    good=sum(z if b else y for b,(x,y,z,t)in zip(B,Y))
    lost=sum(t if b else x for b,(x,y,z,t)in zip(B,Y))
    both=lambda a:out((F(a,N),F(a+u,N)))
    return dict(old=both(old),repair=both(good),damage=both(lost),absolute=both(old+good-lost),
       net=out((F(good-lost-u,N),F(good-lost+u,N))),conditional=out((F(lost,old+u),F(lost+u,old))))
def edge(data,B,A):
    _,_,N,(R,L,U,V)=data
    idx=[i for i,(b,t)in enumerate(zip(B,A))if b!=t]
    old=sum(x if b else y for b,x,y in zip(B,R,L))
    bad=sum(y if b else x for b,x,y in zip(B,R,L))
    good=sum(L[i]if B[i]else R[i]for i in idx)
    lost=sum(R[i]if B[i]else L[i]for i in idx)
    extra=sum(V[i]if B[i]else U[i]for i in idx)
    risk=sum(U[i]if B[i]else V[i]for i in idx)
    interval=lambda a,b:out((F(a,N),F(b,N)))
    return dict(old=interval(old,N-bad),repair=interval(good,good+extra),damage=interval(lost,lost+risk),
        net=interval(good-lost-risk,good+extra-lost),conditional=out((F(lost,N-bad),F(lost+risk,old))))
class Shared:
    def __init__(self,width=16):
        _,old,new=c.p.cases()[0]
        blocks=a.parts(old,new,width)
        self.laws=[c.r.LAWS[i]for i in (3,5)]
        self.data=[joint(law,blocks)for law in self.laws]
        self.start=table(c.initial())
        need(all(b==(i//17<=20 and i%17<=8)for i,b in enumerate(self.start)),'seed padding')
    def propose(self,W,cap=300000):
        # Pick one unused address, maximizing the smaller nominal lower gain.
        B=table(W)
        candidates=[]
        for i,b in enumerate(B):
            if b!=self.start[i]:continue
            gains=[];losses=[]
            for _,_,N,(R,L,U,V) in self.data:
                good=L[i]if b else R[i]
                lost=R[i]+U[i]if b else L[i]+V[i]
                gains.append((good-lost)*m.S//N)
                losses.append(m.up(lost*m.S,N))
            if min(gains)>=1000 and max(losses)<=cap:
                candidates.append((min(gains),-max(losses),IDX[i],gains,losses))
        return sorted(candidates,reverse=True)
    def score(self,W,ppm):
        B=table(W)
        rows=[]
        for data,law in zip(self.data,self.laws):
            z=original(data,B)
            z['drift']=m.evaluate(z,law,ppm)
            rows.append(z)
        return rows
    def compare(self,W,V,ppm):
        B=table(W);A=table(V)
        rows=[]
        for data,law in zip(self.data,self.laws):
            z=edge(data,B,A)
            q=m.evaluate(z,law,ppm)
            q['margin']=q['old']-1000*q['damage']
            q['passed']=q['net']>0 and q['margin']>0
            z.update(drift=q,combined=q['net'],passed=q['passed'])
            rows.append(z)
        return rows
