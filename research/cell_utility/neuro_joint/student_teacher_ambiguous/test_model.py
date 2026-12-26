from unittest import TestCase
from . import model as m


class Charges(TestCase):
    def test_account(self):
        a=m.a
        g=m.G
        first=[g//2-1,g//2+1]
        record=dict(first=first,pilot=[g,g],active=[[first[0]*i,first[1]*i] for i in (63,62,61)])
        cases=[(a.Gate(a.NOW),a.Flow(a.FULL,a.ZERO,a.ZERO)),(a.Gate(a.NO),a.Flow(a.ZERO,a.ZERO,a.ZERO)),
               (a.Gate(a.ONCE,0),a.Flow(first,a.ZERO,a.ZERO)),(a.Gate(a.TWICE,0),a.Flow(a.ZERO,a.FULL,first)),
               (a.Gate(a.WINDOW,0,-3,3),a.Flow(first,first,(g//3,g//3+1)))]
        for gate,flow in cases:
            row=m.contribution(record,gate,flow)
            for side in (0,1):
                gain=m.reward(record,gate,flow,side,False)
                self.assertEqual(gain,row["early"][side]+row["late"][side])
                self.assertEqual(gain+row["primary"][side]+row["repeat"][side],
                                 m.reward(record,gate,flow,side,True))

    def test_pay(self):
        a=m.a
        g=m.G
        window=a.Gate(a.WINDOW,0,-8,8)
        f=a.Flow((g//2,)*2,(g//4,)*2,(g//8,)*2)
        record=dict(first=[g]*2,pilot=[g]*2,active=[[i*g]*2 for i in (63,62,61)])
        model=dict(delta=a.PRIMARY,tape={tag:[record] for tag in m.f.KINDS},catalog={window:(a.FULL,[f]*4)})
        fees=m.account(model,[window])[m.H]
        self.assertEqual(fees["declare"],[5*g//8]*2)
        self.assertEqual(fees["sent"],[(8*2+2+4*62+61)*g//8]*2)
