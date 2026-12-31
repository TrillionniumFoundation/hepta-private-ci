"""Robust binary Bellman recursion on the signed answer change.
Only the unresolved terminal sign uses a separate event bound.
"""
from pathlib import Path
from functools import lru_cache
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r8_dual as d
import r8_moment as m
import r8_adaptive as a
import r7_core as c
from r7_core import need
D=m.D;Y=m.S;S=10**15
ZERO=(0,0)
@lru_cache(1)
def basis():
    _,old,new=c.p.cases()[0]
    blocks=a.parts(old,new,0)
    known=[a.expand(c.r.LAWS[i],blocks)[1][0][:2]for i in (0,1,2,4)]
    by={}
    for w,flag in enumerate(new.boxes()[0]):
        if flag>0:by.setdefault((w.bit_count(),w&15),[]).append(w)
    return known,by
def terminals(W,V):
    _,by=basis()
    idx=c.edits(W,V)
    B=c.bits(W)
    out={}
    for j in idx:
        count,g,q,z=j//1088,(j//272)%4,(j//16)%17,j%16
        # Sign of (new - old) correctness conditional on truth+.
        t=S if B[j] else -S
        for w in by.get((q,z),()):
            for k,s,v in ((count,w,t),(48-count,65535-w,-t)):
                row=out.setdefault((k,g),{})
                need(s not in row,'overlap')
                row[s]=(-v,v)
    return out
def bellman(leaf,law,ppm):
    name,n,p,h,sw=law
    need(n==64 and 0<=ppm<=500 and type(ppm)is int,'law')
    em=p*(D//20)
    rate=h*(D//8)
    def step(t,lo,hi):
        # First minimize over emissions at both current truth values.
        a,b=lo;x,y=hi
        neg=(em*a+(D-em)*x-ppm*abs(a-x))//D
        pos=(em*y+(D-em)*b-ppm*abs(y-b))//D
        if t in sw:return pos,neg
        if not h or not t:return neg,pos
        penalty=ppm*abs(pos-neg)
        return (((D-rate)*neg+rate*pos-penalty)//D,
                ((D-rate)*pos+rate*neg-penalty)//D)
    values={}
    for k,row in leaf.items():
        if k in values:continue
        for t in range(63,47,-1):
            row={j:step(t,row.get(j*2,ZERO),row.get(j*2+1,ZERO))
                    for j in {i//2 for i in row}}
        q=row[0]
        values[k]=q
        mirror=(48-k[0],k[1])
        if mirror==k:need(q==q[::-1],'central symmetry')
        else:values[mirror]=q[::-1]
    @lru_cache(None)
    def prefix(t,n,d0,last):
        if t==48:return values.get((n,a.d.group(n,d0)),ZERO)
        lo=prefix(t+1,n,min(27,d0+int(t>0 and last==1)),0)
        hi=prefix(t+1,n+1,min(27,d0+int(t>0 and last==0)),1)
        return step(t,lo,hi)
    neg,pos=prefix(0,0,0,0)
    prefix.cache_clear()
    need(neg==pos,'initial mirror')
    return (neg+pos)//2
def certificate(case,W,V,ppm,check=True):
    known,_=basis()
    leaf=terminals(W,V)
    B=c.bits(W);idx=c.edits(W,V)
    result=d.perturbed(case,W,V,ppm)
    for z,(A,C),((R,L,U,T),_),i in zip(result,known,case.Y,(0,1,2,4),strict=True):
        law=c.r.LAWS[i]
        ok=sum(C[j]if B[j]else A[j]for j in idx)
        bad=sum(A[j]if B[j]else C[j]for j in idx)
        f=sum(L[j]if B[j]else R[j]for j in idx)-ok
        g=sum(R[j]+U[j]if B[j]else L[j]+T[j]for j in idx)-bad
        need(f>=0 and g>=0,'subset')
        if check:
            nominal=bellman(leaf,law,0)
            need(0<=(ok-bad)*S-nominal*c.N<=128*c.N,'nominal recursion')
        minimum=bellman(leaf,law,ppm)
        repair,kr=m.optimal(law,ppm,f*Y//c.N,False)
        lost,kl=m.optimal(law,ppm,m.up(g*Y,c.N),True)
        bound=minimum*Y//S+repair-lost
        q=z['drift']
        z['bellman']=dict(known_nominal_floor=(ok-bad)*Y//c.N,known_floor=minimum*Y//S,
            tail_repair_floor=repair,tail_damage_ceiling=lost,orders=[kr,kl],net=bound)
        z['combined']=max(q['net'],bound)
        z['passed']=z['combined']>0 and q['margin']>0
    return result
