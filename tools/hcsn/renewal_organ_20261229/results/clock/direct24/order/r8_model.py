"""Strict within-law editing on a frozen R6 lineage and signed-difference certificates."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
import r8_dual as d
import r8_signed as signed
from r7_core import need
def served(case,W,ppm):
    z=d.post(case,W,ppm)
    return z[0]['absolute'][0]>=810000000 and all(row['drift']['passed']for row in z)
def score(case,W):
    row=d.radius(case,W)
    return min(z['ppm']for z in row)
class Model(d.Dual):
    def constraint(self,W,ppm,slack=0):
        M,b=super().constraint(W,ppm,slack)
        # Remove the proposal-only safety term from Dual. Certify the
        # signed score difference directly using the Bellman recursion.
        B=c.bits(W)
        for j,((R,L,U,T),_) in enumerate(self.Y):
            M[j+8]=[l-r-u if bit else r-l-t for bit,r,l,u,t in zip(B,R,L,U,T)]
        return M,b
    def validate(self,W,V,ppm,slack=0,contract=None):
        need(slack==0,'strict')
        M,b=self.constraint(W,ppm,0)if contract is None else contract
        idx=c.edits(W,V)
        need(len(idx)>0 and all(sum(row[i]for i in idx)>=v for row,v in zip(M,b)),'linear')
        z=d.post(self,V,ppm)
        need(all(row['drift']['passed']for row in z)and z[0]['absolute'][0]>=810000000,'original')
        y=signed.certificate(self,W,V,ppm)
        need(all(row['net'][0]>=1000 and row['passed']for row in y),'predecessor')
        first=c.initial()
        total=y if W==first else signed.certificate(self,first,V,ppm)
        need(all(row['net'][0]>=1000 and row['passed']for row in total),'cumulative')
        return dict(previous=y,original=z,cumulative=total,flips=idx,ppm=ppm,
                    before=c.sha(W),after=c.sha(V),distance_to_seed=len(c.edits(first,V)))
