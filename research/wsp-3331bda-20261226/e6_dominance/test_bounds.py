import unittest
from bounds import *
from itertools import product

def all_distributions(atoms,n):
    for v in product(range(n+1),repeat=len(atoms)):
        if sum(v)==n:yield dist(zip(atoms,(F(i,n) for i in v)))
class Verify(unittest.TestCase):
    def test_tv(self):
        atoms=[(F(-1),3),(F(0),1),(F(1),7)]
        d=list(all_distributions(atoms,10))
        for row in d[::6]:
            q=[r for r in d if set(dict(r))<=set(dict(row))]
            for sign in [-1,1]:
                for t in [F(-1),F(0),F(1,3),F(1)]:
                    for rad,v in extremal(row,t,(F(0),F(1,10),F(7,10),F(1)),sign).items():
                        assert v==min(sum(sign*value(x,t)*p for x,p in r) for r in q if tv(row,r)<=rad)
    def test_common_background(self):
        a=list(all_distributions([(F(-1),3),(F(0),1),(F(1),7)],5))
        s=F(1,40)
        for b in a:
            for q in a:
                u,t=terms(b,q,(F(0),))[F(0)]
                fixed=dist([((-t,1),F(1))])
                def add(v):return mix([(1-s,fixed),(s,v)])
                assert utility(add(q))-utility(add(b))==s*u
                assert utility(q)-utility(b)>=u
    def test_accept_more(self):
        b=dist([((F(-11,10),3),F(1,4)),((F(9,10),3),F(3,4))])
        a=dist([((F(-1),1),F(13,50)),((F(1),1),F(37,50))])
        assert not fosd(b,a) and check(b,a)['lower'][0]>0
if __name__=='__main__':unittest.main()
