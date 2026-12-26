from fractions import Fraction as Q
from unittest import TestCase

from . import fit as p

S=p.S


class Candidate(TestCase):
    def test_tails(self):
        k=2
        rate=[0,S//8,0,S//8,S//8,S//8,S//8,0,3*S//8]
        v=[4*S,6*S,7*S,19*S,22*S]
        result=p.expected(rate,k,v,23*S)
        expected=[]
        for x in range(-k,k+1):
            total=0
            for j,mass in enumerate(rate):
                y=x+j-2*k
                total+=mass*(0 if y< -k else 23*S if y>k else v[y+k])
            expected.append(total//S)
        self.assertEqual(result,expected)

    def test_search(self):
        flip=p.search(lambda x:2<x<8)
        self.assertEqual(flip[0],"2")
        self.assertEqual(Q(flip[1]),Q(4097,2048))
        self.assertIsNone(p.search(lambda x:True))

    def test_none(self):
        k=1
        row=[0,0,S,0,0]
        data=dict(k=k,prices=[2*S,S,S//2],visible={"hidden":{"digits":row}},
                  h=[4*S]*17,i=[4*S]*17)
        policy=p.propose(data,0)
        self.assertEqual(policy[1],p.d.LOCAL)
        self.assertEqual(p.evaluate(policy,data)["resource"],[0,0])
