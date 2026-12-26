from fractions import Fraction as F
import json
from math import comb
import unittest

import numpy as np

from . import menu as u,moments as m,train


class Moments(unittest.TestCase):
    def test_history(self):
        for population in ("mixed","half","high","low"):
            mu=m.truth(population)
            for n in m.DEPTHS:
                total=0
                for k in range(n+1):
                    plus,minus=m.history(mu,n,k)
                    total+=plus+minus
                    parts=[]
                    for sign in (1,-1):
                        parts.append(sum(weight*comb(n,k)*((1+x)/2)**k*((1-x)/2)**(n-k)*
                                         (1+sign*x)/2 for x,weight in m.population(population)))
                    self.assertEqual(parts,[plus,minus])
                self.assertEqual(total,1)
        self.assertEqual(m.truth("half")[1],m.truth("mixed")[1])
        self.assertNotEqual(m.truth("half")[2],m.truth("mixed")[2])
        self.assertNotEqual(m.truth("mixed")[4],m.truth("mixed")[2]**2)

    def test_deletion(self):
        stats=m.tick((0,0,0),(1,-1),1)
        self.assertEqual(stats,(1,0,-1))
        with self.assertRaises(ArithmeticError):
            m.tick(stats,(-1,-1),-1)
        with self.assertRaises(ArithmeticError):
            m.tick(stats,(True,-1),1)
        self.assertEqual(m.tick(stats,(-1,1),-1),(0,0,0))
        opposite=m.fit((0,64,0))
        self.assertEqual(opposite[2],0)

    def test_duplicate_and_average(self):
        for size in m.SIZES:
            pairs,z=m.sample("high",size)
            reps,d=m.sample("high",size,True)
            self.assertEqual(len(reps),3)
            self.assertEqual(sum(w for _,w in reps),d)
            self.assertEqual(sum(w for _,w in pairs),z)
            self.assertEqual(sum((p[0]-p[-1])*w for p,w in pairs),z*size*m.truth("high")[1])

    def test_envelope_ties(self):
        table=np.zeros((len(u.CASES),3,2,4),dtype=np.int64)
        table[:,1,0,0]=2
        table[:,2,1,0]=2
        table[:,0,:,0]=1
        policy=u.Selector(table)
        for p,choice in [(F(1,2),0),(F(0),2),(F(51,100),1),(F(1),1)]:
            self.assertEqual(policy.profiles[policy.index(p)],[choice]*len(u.CASES))

    def test_record(self):
        record=json.loads((train.HERE/"lock.json").read_bytes())
        self.assertEqual(record["edits"],m.audit())
        self.assertEqual(record["selector"]["cuts"][0],"0")
        self.assertEqual(record["selector"]["cuts"][-1],"1")
