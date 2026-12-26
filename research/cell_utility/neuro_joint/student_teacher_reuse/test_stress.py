from unittest import TestCase
from . import stress as s


class Gate(TestCase):
    def test_response(self):
        a=s.a
        rows=[]
        for i in range(4):
            row=[0]*(2*s.R+1)
            row[0]=row[-1]=s.T//(2 if i not in (0,2) else 4)
            row[s.R]=s.T-sum(row)
            rows.append(row)
        tails=a.read(rows)
        for gate in ((a.ONCE,4,0,0),(a.WINDOW,1,-40,40),(a.TWICE,2*s.R,0,0)):
            plan=s.polynomial(gate,rows,tails)
            for q in (0,1,10**8,15*10**7,s.D//2,s.D):
                exact,_=a.full_precision(rows,tails,gate,q)
                value=s.branch(plan,q)
                self.assertLessEqual(max(abs(x-y) for x,y in zip(exact,value)),1)
