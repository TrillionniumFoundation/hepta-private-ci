from collections import defaultdict
from dataclasses import replace
import unittest

import numpy as np

from .fit import accumulate,solve_one
from .inputs import extract,matrix,N,View,VIEWS,shift
from .score import record,bin_summary,contrasts


def user(text):
    return dict(speaker="USER",utterance=text,frames=[])


def assistant(text,call=""):
    return dict(speaker="SYSTEM",utterance=text,frames=[dict(
        service_call=dict(method=call,parameters={"value":"hidden"}))] if call else [])


class Context(unittest.TestCase):
    def test_causal(self):
        a = [user("what"),assistant("first answer","secret"),user("next")]
        one = list(extract(dict(turns=a+[assistant("yes","tool")])))
        two = list(extract(dict(turns=a+[assistant("no"),user("future"),assistant("ok")])))
        self.assertEqual(one[1][0],two[1][0])
        self.assertNotEqual(one[1][1],two[1][1])
        self.assertEqual(one[1][0],View(2,1,1,("next",),("first","answer")))
        a[1] = assistant("first answer","other")
        self.assertEqual(list(extract(dict(turns=a+[assistant("yes","tool")]))),one)

    def test_unaligned_and_empty(self):
        seq = [assistant("prior"),user("earlier"),user("latest"),assistant("ok"),user("end")]
        self.assertEqual(list(extract(dict(turns=seq))),
                         [(View(2,0,2,("latest",),("prior",)),0)])
        x = matrix([View(1,0,1,(),())])
        self.assertEqual(x.nnz,5)
        self.assertEqual(x.shape,(1,N))

    def test_alignment(self):
        v = View(1,0,1,("a","b"),("c","d"))
        z = replace(v,previous=("x","y"))
        u = replace(v,user=("something",))
        x = matrix([v,z,u])
        self.assertFalse((x[0,VIEWS["user"]]!=x[1,VIEWS["user"]]).nnz)
        self.assertFalse((x[0,VIEWS["assistant"]]!=x[2,VIEWS["assistant"]]).nnz)
        self.assertTrue((x[0,2624:-1]!=x[1,2624:-1]).nnz)
        self.assertTrue(np.all(x.multiply(x).sum(axis=1)<=8+1e-12))
        g = np.array([0,0,1])
        self.assertEqual(shift([v,v,z],g),[z,z,v])
        with self.assertRaises(ValueError):
            shift([v],np.array([0]))

    def test_linear_update(self):
        rng = np.random.default_rng(104)
        h = np.zeros((N,N))
        b = np.zeros((N,2))
        v = [View(i+1,i,1,(str(i),),()) for i in range(10)]
        x = matrix(v)
        y = np.eye(2)[rng.integers(2,size=len(v))]
        for k,w in ((slice(None),1),(slice(6,None),-1)):
            m = (x[k].T@x[k]).tocoo()
            m.sum_duplicates()
            accumulate(h,b,m,x[k].T@y[k],w)
        ix = np.unique(x.indices)
        expected = x[:6,:][:,ix].toarray()
        head,result = solve_one(h,b,ix)
        self.assertLess(result["residual"],1e-10)
        self.assertTrue(np.allclose(h[np.ix_(ix,ix)],expected.T@expected))
        self.assertEqual(head.shape,(len(ix),2))

    def test_conflict_bound(self):
        v = View(1,0,1,(),())
        c = defaultdict(lambda:[0,0])
        record(c,matrix([v,v,replace(v,turns=2)]),np.array([0,1,1]))
        self.assertEqual(sum(min(t) for t in c.values()),1)

    def test_binary(self):
        y = np.array([1,0,1,1])
        z = np.array([-1,1,0,1])
        g = np.array([0,0,0,1])
        score = bin_summary(z,y,g,np.array([True,False,False,True]))
        self.assertEqual(score["hit"],.5)
        self.assertEqual(score["step"],.25)
        self.assertEqual(score["ties"],1)
        self.assertEqual(score["missed"],1)
        cases = contrasts(dict(cross=y,frozen=np.zeros(4),user=y))
        self.assertFalse(cases["user"]["passed"])
