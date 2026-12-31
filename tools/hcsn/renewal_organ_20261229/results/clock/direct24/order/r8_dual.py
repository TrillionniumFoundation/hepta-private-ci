"""Immediate predecessor and original-parent drift tests on the same field."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
import r8_adaptive as a
import r8_moment as m
from r7_core import need,out
N=c.N;S=c.S
def previous(case,W,V):
    bit=c.bits(W);idx=c.edits(W,V)
    ans=case.previous(W,V)
    for z,((R,L,U,V),_) in zip(ans,case.Y):
        good=sum(L[i]if bit[i]else R[i]for i in idx)
        lost=sum(R[i]if bit[i]else L[i]for i in idx)
        gift=sum(V[i]if bit[i]else U[i]for i in idx)
        risk=sum(U[i]if bit[i]else V[i]for i in idx)
        z['repair']=out((F(good,N),F(good+gift,N)))
        z['damage']=out((F(lost,N),F(lost+risk,N)))
    return ans
def perturbed(case,W,V,ppm):
    z=previous(case,W,V)
    for row,i in zip(z,(0,1,2,4),strict=True):
        q=m.evaluate(row,c.r.LAWS[i],ppm)
        q['margin']=q['old']-1000*q['damage']
        q['passed']=q['net']>0 and q['margin']>0
        row['drift']=q
    return z
def post(case,V,ppm):
    ans=c.summarize(case.X,V)
    for row,law in zip(ans,c.r.LAWS):row['drift']=m.evaluate(row,law,ppm)
    return ans
def radius(case,V):
    y=c.summarize(case.X,V)
    return [m.search(z,law,500)for z,law in zip(y,c.r.LAWS)]
class Dual(a.Adaptive):
    def constraint(self,W,ppm,slack=0):
        need(type(ppm)is int and 1<=ppm<=500 and slack==0,'strict')
        M,b=super().constraint(W,1,0)
        # A proposal heuristic. Acceptance always recomputes both nonlinear tests.
        goals=[56650000,max(30000,1810*ppm),max(30000,1030*ppm),max(300000,1710*ppm)]
        reserve=[520,970,670,830]
        B=c.bits(W)
        for i,((Y,u,_),g,z)in enumerate(zip(self.short,goals,reserve)):
            good=sum(s if flip else a1 for flip,(a0,a1,s,t)in zip(B,Y))
            lost=sum(t if flip else a0 for flip,(a0,a1,s,t)in zip(B,Y))
            o=sum(a0+t for a0,a1,s,t in Y)
            b[i]=c.scaled(F(g,S))-(good-lost-u)
            b[i+4]=lost+u+c.scaled(F(z*ppm,S)-F(o,100*N))
        for i,k in enumerate((18,34,19,30)):
            # Additional nominal net requested in proportion to changed mass.
            M[i+8]=[g+(d*k*ppm)//100000 for g,d in zip(M[i+8],M[i+12])]
        return M,b
    def validate(self,W,V,ppm,slack=0,contract=None):
        need(slack==0,'strict')
        M,b=self.constraint(W,ppm,0)if contract is None else contract
        idx=c.edits(W,V)
        need(len(idx)>0 and all(sum(row[i]for i in idx)>=v for row,v in zip(M,b)),'linear')
        z=post(self,V,ppm)
        need(all(row['drift']['passed']for row in z)and z[0]['absolute'][0]>=810000000,'original')
        y=perturbed(self,W,V,ppm)
        need(all(row['net'][0]>=1000 and row['drift']['passed']for row in y),'predecessor')
        return dict(previous=y,original=z,flips=idx,ppm=ppm,before=c.sha(W),after=c.sha(V))
