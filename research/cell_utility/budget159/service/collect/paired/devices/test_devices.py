from unittest import TestCase
from .peer import make,replay,advance,decide,act,ALL,STOPS
from ..bench import step


class Devices(TestCase):
    def setUp(self):
        self.seed="01"*32
        self.round=[act(self.seed,[],i)["packet"] for i in ALL]

    def test_missing(self):
        self.assertRaises(ValueError,replay,self.seed,[self.round[:-1]])
        self.assertRaises(ValueError,replay,self.seed,[self.round,self.round])
        self.assertRaises(ValueError,replay,self.seed,[self.round[1:]+self.round[:1]])
        self.assertRaises(ValueError,replay,"02"*32,[self.round])
        self.round[0][3][0][3]=STOPS[0]+1
        self.assertRaises(ValueError,replay,self.seed,[self.round])

    def test_erasure(self):
        decisions=decide(replay(self.seed,[self.round])[0])
        for i in ALL:
            partial=self.round[:i]+self.round[i+1:]
            state,_=replay(self.seed,[partial],i)
            self.assertEqual([row[i] for row in decisions],[u[0] for u in decide(state)])

    def test_prior(self):
        for n in (1,70,8192,53440):
            for a in range(3):
                row=[int(i==a)*n for i in range(3)]
                for prev in ((0,0),(1,-1),(0,-1),(-1,1)):
                    self.assertEqual([x+1 for x in advance([row],prev)],
                                     list(step(row+[x+1 for x in prev])))
