import unittest

import numpy as np

from dialogue_data import features,lexical,pairs,VOCAB
from dialogue_model import fit,select,structure


class Visible(unittest.TestCase):
    def test_future(self):
        q = dict(speaker="USER",utterance="Two seats?",frames=[])
        a = dict(speaker="SYSTEM",utterance="one",frames=[dict(service="a")])
        b = dict(speaker="SYSTEM",utterance="a different day",frames=[
            dict(service="b",service_call={"method":"request"})])
        u = list(pairs(dict(turns=[q,a,q,b])))
        v = list(pairs(dict(turns=[q,b,q,a])))
        self.assertEqual(u[0][0],v[0][0])
        self.assertNotEqual(u[0][1],v[0][1])
        self.assertNotEqual(u[1][0],v[1][0])
        self.assertEqual(len(u[1][0][0]),65)
        self.assertEqual(sum(u[0][0][0][:9]),0)

    def test_prior(self):
        a,u,v = features("Yes. Today?","It is $5",4,3)
        self.assertTrue(all(x in (True,False) for x in a))
        self.assertEqual(sum(a[:9]),7)
        self.assertEqual(structure(np.array([a])).shape,(1,17))
        self.assertIn(VOCAB,lexical([],[]))
        self.assertNotEqual(lexical(u,v),lexical(v,u))

    def test_balance(self):
        y = np.array([0,0,0,1])
        self.assertEqual(select(y,np.ones(4))["threshold"],50)
        self.assertEqual(select(y,y)["numerator"],6)
        r = select(y,np.asarray([.44,.44,.44,.45]))
        self.assertEqual(r["threshold"],45)
        self.assertEqual(r["true_call"],1)

    def test_pool(self):
        x = np.asarray([[1,0],[1,1],[0,1],[0,1]],dtype=np.uint8)
        y = np.asarray([0.,1.,0.,1.])
        p,q = x[:2].astype(float),x[2:].astype(float)
        a = p.T@p+q.T@q+4*np.eye(2)
        b = p.T@y[:2]+q.T@y[2:]
        self.assertTrue(np.array_equal(np.linalg.solve(a,b),fit(x,y)))
