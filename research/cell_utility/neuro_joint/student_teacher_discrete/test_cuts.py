from itertools import product
from unittest import TestCase
from . import cuts as c


class Prune(TestCase):
    def test_payment(self):
        rows=[]
        for m in (1,2,4):
            row=[(c.BUDGET*z//8,z*m*c.G,z) for z in range(5)]
            price=20*c.P
            mx=max(y*c.UNIT-x*price for x,y,_ in row)
            rows.append([c.Option(mx-y*c.UNIT+price*x,x,y,k) for x,y,k in row])
        upper=sum(x[0].deficit for x in rows)+price*c.BUDGET
        branch=c.Branch(upper,price,0,rows)
        for goal in range(20):
            trim=c.trim(branch,goal*c.G)
            for path in product(*rows):
                risk=sum(x.risk for x in path)
                score=sum(x.score for x in path)
                slack=sum(x.deficit for x in path)+price*(c.BUDGET-risk)
                self.assertEqual(slack,upper-score*c.UNIT)
                if risk<=c.BUDGET and score>=goal*c.G:
                    self.assertTrue(all(x in row for x,row in zip(path,trim,strict=True)))
