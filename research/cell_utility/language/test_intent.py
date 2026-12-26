import json
import unittest
from .intent import HERE, cue, label, nearby, norm, partition, signature


class Topic(unittest.TestCase):
    def test_labels_and_ambiguity(self):
        self.assertEqual([label(s) for s in ("track_order","cancel_order",
                         "change_shipping_address","track_refund")],[0,1,2,3])
        self.assertEqual(cue("cancel my order and track it"),3)
        self.assertEqual(cue("return all"),3)

    def test_filter(self):
        self.assertEqual(norm("Track {{Order Number}} #123"),"track")
        self.assertEqual(signature("please help me"),signature("help"))
        self.assertTrue(nearby(set("abcde"),set("abcd")))
        self.assertFalse(nearby(set("abcde"),set("abcf")))
        data = [(f"where is my {word}", "one") for word in "abcdefghijk"]
        dev,test,stats = partition(data+data+[("where is my a","two")])
        self.assertEqual(stats["conflicts"],1)
        self.assertTrue(all(not nearby(set(a.split()),set(b.split())) for a,_ in dev for b,_ in test))

    def test_matrix_accounting(self):
        import numpy as np
        lock = json.loads((HERE/"freeze.json").read_bytes())
        for m in json.loads((HERE/"results.json").read_bytes()).values():
            a = np.array(m["matrix"])
            self.assertEqual(a.sum(),lock["stats"]["kept"])
            self.assertEqual(a[3,:3].sum(),m["outside_fp"])
            self.assertAlmostEqual(np.mean(a.diagonal()/a.sum(axis=1)),m["macro"])
