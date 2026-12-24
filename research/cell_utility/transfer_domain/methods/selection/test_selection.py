from collections import Counter,defaultdict
import unittest

import numpy as np
from scipy.sparse import csr_matrix

from .fit import COLUMNS,history,views,prior,D
from .score import conflict,floor,strata,choose,comparison


def user(text):
    return dict(speaker="USER",utterance=text)


def system(service,method):
    return dict(speaker="SYSTEM",utterance="visible",
        frames=[dict(service=service,service_call=dict(method=method,parameters={}))])


class Selection(unittest.TestCase):
    def test_forward_only(self):
        item = dict(dialogue_id="a",turns=[user("a"),system("Z_3","See"),user("x"),system("D_1","Do")])
        self.assertEqual(list(history(item)),[None,("Z_3","See")])
        x,a,*_ = views([item])
        another = dict(item,turns=item["turns"][:-1]+[system("novel","different")])
        y,b,*_ = views([another])
        self.assertEqual((a!=b).nnz,0)
        self.assertEqual((x!=y).nnz,0)
        self.assertEqual(a.shape,(2,D))
        self.assertEqual((a[:,COLUMNS["recent"]]!=x).nnz,0)
        self.assertEqual(len(COLUMNS["transition"]),3905)
        self.assertTrue(set(COLUMNS["original"]).issubset(COLUMNS["transition"]))

    def test_buckets(self):
        values = prior([None,("Task_1","See"),("Task_2","See"),("Task_2","Do")])
        self.assertEqual(np.linalg.norm(values[0]),0.)
        self.assertTrue(np.allclose(np.linalg.norm(values[1:],axis=1),1.))
        self.assertTrue(np.array_equal(values[1],values[2]))
        self.assertFalse(np.array_equal(values[2],values[3]))

    def test_methods(self):
        names = ["Read","Set","Set"]
        dev = ["Set","Set","Read"]
        def matrix(x,y):
            return np.equal.outer(x,y).astype(int)
        a = matrix(names,dev)
        self.assertEqual(choose(np.array([[1,2,3]])@a).tolist(),[-2])
        self.assertTrue(np.array_equal(a,matrix(["X","Y","Y"],["Y","Y","X"])))
        self.assertFalse(np.array_equal(a,matrix(names,["X","Set","Read"])))
        # Permuting target columns alone permutes scores.
        self.assertTrue(np.array_equal(a[:,[1,2,0]],matrix(names,["Set","Read","Set"])))

    def test_conflicts(self):
        c = defaultdict(Counter)
        conflict(c,csr_matrix([[1,0],[1,0],[1,1],[1,0]]),[1,0,1,2])
        self.assertEqual(floor(c),dict(distinct=2,conflicts=1,minimum_wrong=2))

    def test_separation(self):
        p = np.array([0,1,-2,-1])
        y = np.array([1,1,0,-1])
        d = strata(p,y,np.ones(4),[("a","Book"),("b","Book")],np.array([0,1,2,2]))
        self.assertEqual(d["all"]["n"],3)
        self.assertEqual(d["all"]["wrong_provider"],1)
        self.assertEqual(d["all"]["method_only"],2)
        self.assertEqual(d["all"]["final"],1)
        self.assertEqual(d["switch"]["n"],1)
        self.assertEqual(d["collision"]["n"],3)

    def test_pairing(self):
        b = np.arange(1,5)*.1
        t = comparison(dict(mean_CM=b,original_C=b,transition_C=b-.01))
        self.assertFalse(t["original_C"]["passed"])
        self.assertTrue(t["transition_C"]["passed"])
