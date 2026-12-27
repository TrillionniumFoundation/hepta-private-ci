"""Offset, factorial weighting, identity and data separation checks."""
from pathlib import Path
import json
import unittest

import numpy as np

from transfer_extract import select
from transfer_fit import compare,inputs,labels,subset
from transfer_inputs import data,dictionary,report
from transfer_tools import audit,tally


class Words(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = data()
        cls.x = dictionary(cls.rows)

    def test_offsets(self):
        self.assertEqual(select([(0,4),(4,5),(4,5),(5,7),(7,9)],3,7),[0,1,2,3])
        for offsets in ([(0,2),(3,4)],[(4,5)],[(0,2),(8,9),(2,4)]):
            with self.assertRaises(ValueError):
                select(offsets,1,4)

    def test_source(self):
        r = report(self.x,self.rows)
        self.assertEqual(r,json.loads(Path(__file__).with_name("transfer_catalog.json").read_bytes()))
        self.assertEqual(r["all"],[512,236,1,472,2544])
        self.assertEqual(r["groups"]["zh"],[64,1,1,24,24])
        self.assertEqual(r["blank"],64)
        self.assertEqual([subset(k,self.x).shape[1] for k in (23,31,63)],[124,185,246])
        with self.assertRaises(ValueError):
            labels(self.rows[64:128])

    def test_balanced(self):
        g = [1,2,4,8,3,3]
        self.assertEqual(tally(g,g),[6,6,8,0,0,0,120,120])
        self.assertEqual(tally(g,[0]*6),[6,0,0,0,6,6,0,120])
        with self.assertRaises(ValueError):
            tally([1],[False])

    def test_training(self):
        y = labels(self.rows[:64])
        p,c = compare(self.x,y)
        self.assertFalse(any(t["unequal"] for t in c.values()))
        r = audit(self.rows[64:],p)
        self.assertFalse(r["pass_rule"])
        self.assertEqual(r["loss"],["near2","es"])
        self.assertEqual(r["results"]["raw_23"]["overall"],[512,163,825,18,349,106,1304,2880])

    def test_norm(self):
        rng = np.random.default_rng(74)
        vectors = {"s":rng.normal(size=(576,3,5)),"q":rng.normal(size=(576,3,4))}
        all_x = dict(inputs(self.x,vectors))
        both = all_x["both_span"]
        self.assertEqual(both.shape,(576,10))
        np.testing.assert_allclose(np.linalg.norm(both[:,:-1],axis=1),4.)
        np.testing.assert_allclose(both[:,:5]*np.sqrt(2),all_x["s_span"][:,:-1])
        np.testing.assert_allclose(both[:,5:-1]*np.sqrt(2),all_x["q_span"][:,:-1])
