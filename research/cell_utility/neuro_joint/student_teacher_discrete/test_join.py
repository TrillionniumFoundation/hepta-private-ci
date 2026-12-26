from itertools import product
from unittest import TestCase
from . import join as j


class Combinations(TestCase):
    def test_duplicate(self):
        data=[j.Point(i%7,(i*5)%4,i) for i in range(61)]
        a=j.Available(data)
        for k in range(9):
            for t in range(-1,7):
                expected=[z.code for z in data if z.score>=t and z.risk<=k]
                self.assertEqual(sorted(z.code for z in a.find(k,t)),expected)

    def test_rule(self):
        c=j.c
        for m in range(1,6):
            rows=[]
            upper=0
            price=c.P
            for i in range(m):
                risk=lambda z:c.BUDGET*(i+z)%((i+2)*c.BUDGET)//8
                chosen=[(risk(z),z*(i%2+1)*10**10,y) for z,y in enumerate((-1071,-1,0,1071))]
                q=max(score*c.UNIT-p*price for p,score,_ in chosen)
                upper+=q
                row=[c.Option(q-score*c.UNIT+p*price,p,score,y) for p,score,y in chosen]
                rows.append(sorted(row,key=lambda v:v.deficit))
            upper+=c.BUDGET*price
            b=c.Branch(upper,price,0,rows)
            for target in (0,10**10,15*10**10,10**12):
                expected={tuple(u.code for u in z) for z in product(*rows)
                          if sum(u.risk for u in z)<=c.BUDGET and sum(u.score for u in z)>=target}
                found,_=j.join(b,target)
                self.assertEqual({tuple(j.unpack(rec.code,m)) for rec in found},expected)
                self.assertEqual(len(found),len(expected))
