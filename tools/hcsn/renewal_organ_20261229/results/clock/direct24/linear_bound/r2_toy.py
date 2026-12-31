"""Independent exact short-law enumeration plus full-length trajectory witnesses."""
from fractions import Fraction as F
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r2_integer as I
from r2_range import outward

def advance(x,M):
    return [sum(a*t for a,t in zip(row,x) if a)for row in M]
def values(x):
    b,a,d,c,f,g,h,j,_=advance(x,I.T[2])
    return b-d,-(a-c)-F(3,8)*(f-h)-F(3,4)*(g-j)
def example(n):
    x=[F(1,2)]*8+[F(1)]
    for j in range(n):
        x=advance(x,I.T[int(j>=n-2)])
    old,new=values(x)
    assert old>F(13,1000) and new<-F(45,1000)
    return {'length':n,'positive_suffix':2,'prior_deltaB':outward([old,old]),'coupled':outward([new,new])}

def exhaustive(law):
    # Normalized law, both initial signs. Each leaf evaluates the exact binary-rational model.
    _,n,q,h,switches=law
    e=I.F(q,100)
    out=[F(0)for _ in range(5)]
    def visit(t,x,neg,pos):
        if t==n:
            old,new=values(x)
            for y,w in ((False,neg),(True,pos)):
                a=(old>0)==y;b=(new>0)==y
                for i,j in enumerate([a,b,a and not b,b and not a,b-a]):out[i]+=w*j
            return
        z=F(1)if t in switches else F(h,8) if t else F(0)
        a=neg*(1-z)+pos*z
        b=neg*z+pos*(1-z)
        visit(t+1,advance(x,I.T[0]),a*e,b*(1-e))
        visit(t+1,advance(x,I.T[1]),a*(1-e),b*e)
    visit(0,[F(1,2)]*8+[F(1)],F(1,2),F(1,2))
    return out

def check():
    f=I.compile_kernel()
    out={}
    for i,law in enumerate((('constant',9,65,0,()),('markov',10,80,1,()),
                            ('twice',11,80,0,(2,7)),('high',10,80,2,()))):
        a=exhaustive(law)
        for k,b in ((2,4),(5,18),(law[1]-1,32)):
            p=I.bounds(I.integers(f,law,F(law[2],100),k,b))
            for v,(l,h) in zip(a,p.values(),strict=True):
                assert l<=v<=h,(law,v,l,h)
        out[law[0]]={'rows':1<<law[1],'exact':[str(v)for v in a]}
    return dict(short=out,examples=[example(n) for n in (64,96,128)])

if __name__=='__main__':print(json.dumps(check(),sort_keys=True,indent=1))
