"""Test the fixed sign-provider comparison after changing the EWMA coefficient."""
from pathlib import Path
import json,sys
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_tight as t
import r5_frontier as f
import r4_exact as r
H=[33591575,1000000000,1354572,0,0,0,0,13786359]
E=[33903817,1000000000,1020123,5840880,0,0,0,10530422]
def ceiling(X,w):
    _,upper,old=f.features(X)
    assert min(w)>=0 and w[1]>0
    a=F(sum(max(t,0)for t in f.project(upper,w)),r.DEN)
    a+=sum(F(c*x,r.DEN*100)for c,(_,x) in zip(w[4:],old))
    a+=w[0]*(F(old[0][1],r.DEN)-F(81,100))
    z=a/w[1]+F(old[1][1],r.DEN)
    return dict(exact=str(z),upper=f.out((z,z))[1],weights=w)
def write(X,w):
    L,_,O=f.features(X)
    v=f.vote(L,w);g=f.grade(X,v)
    return dict(profile=g,weights=w,u8_hex=v.hex(),prior=[f.out((F(x,r.DEN),F(y,r.DEN)))for x,y in O])
def main():
    X=t.compute(.664,10)
    g=write(X,E)
    print(g['profile'],file=sys.stderr,flush=True)
    c=ceiling(t.compute(None,10),H)
    print(c,file=sys.stderr,flush=True)
    return dict(ewma_coefficient=.664,ewma=g,frozen_hcsn=c)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
