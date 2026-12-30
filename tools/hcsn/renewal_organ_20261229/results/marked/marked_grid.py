"""Independent rational grid checks and invalid-input regression. No grid is used to certify a box."""
from pathlib import Path
from random import Random
from itertools import product
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from marked_test import raw
from marked_order import F,certify,check,compile_row,test_value
def direct(M,beta,h,vs,atoms):
    # Each conditional law has two points of equal probability.
    pv=[F(1)-sum(h*q for q,x,y in atoms)]+[h*q for q,x,y in atoms]
    values=[[vs[0]]]+[[v-x,v-y] for v,(q,x,y) in zip(vs[1:],atoms)]
    centers=[sum(z)/len(z) for z in values]
    mu=sum(t*p for t,p in zip(centers,pv))
    var=sum(p*sum((x-mu)**2 for x in z)/len(z) for z,p in zip(values,pv))
    return [1+var/h-beta**2*max(0,t-mu)**2 for t in centers]

def main():
    r=Random(218719)
    pos=grid_fail=agree=declared=actual=total=0
    for k in range(72):
        m=1+k%3
        M=F(r.randint(1,4),2)
        beta=F(r.randint(1,24),10)
        atoms=[(F(r.randint(1,4),4),F(r.randrange(7),3),F(r.randrange(7),3)) for _ in range(m)]
        branches=[(q,(x+y)/2,(x*x+y*y)/2) for q,x,y in atoms]
        cap=min(F(1),1/sum(a[0] for a in atoms))
        row=compile_row(M,beta,cap,branches)
        result=certify(M,beta,cap,branches)
        pos+=int(result['all_steps'])
        bad=False
        for v in product((-M,-M/2,F(0)),repeat=m+1):
            for h in [cap/1000,cap/2,cap*999/1000,cap]:
                eq=direct(M,beta,h,v,atoms)
                for j,value in enumerate(eq):
                    check(value==test_value(row,v,j,h),'two-point expansion')
                    total+=1
                bad|=min(eq)<0
        check(not (result['all_steps'] and bad),'certificate contradicted')
        grid_fail+=int(bad)
        if not result['all_steps']:
            for j,pair in enumerate(result['coordinates']):
                for t,part in zip((0,cap),pair):
                    if part['ok']:continue
                    declared+=1
                    for e in range(1,100):
                        h=(cap/2**e) if not t else cap*(1-F(1,2**e))
                        if direct(M,beta,h,part['witness'],atoms)[j]<0:
                            actual+=1
                            break
    check(actual==declared,'interior strict witness')
    invalid=0
    for data in [(1,1,1,[(1,0,1)]),(1,1,1,[(1,-1,1)]),(1,1,1,[(1,2,3)]),
                 (1,1,1,[(2,1,1)]),(1,-1,1,[]),(1,1,F(11,10),[]),(1,1,1,[(1,0.5,1)])]:
        try:certify(*data)
        except ValueError:invalid+=1
    check(invalid==7 and certify(1,10,1,[])['all_steps'],'edge cases')
    return dict(rows=72,admitted=pos,grid_fail=grid_fail,negative_endpoint_witnesses=declared,
          strict_interior_witnesses=actual,coordinate_checks=total,invalid_inputs_rejected=invalid)
if __name__=='__main__':print(raw(main()))
