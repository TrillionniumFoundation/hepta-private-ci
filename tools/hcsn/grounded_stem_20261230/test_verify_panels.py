import unittest
from . import verify_panels as c

class Integrity(unittest.TestCase):
    def test_consistent(self):
        self.assertEqual(c.verify(),dict(visual_arms=115,paired_paths=2097152))
    def test_score(self):
        s=c.read("alias_transfer_results")
        s["scores"]["reports"]["g4"]["true_pairs"]+=1
        with self.assertRaises(ValueError):
            c.words(s,c.read("alias_ceiling_results"))
    def test_risk(self):
        d=c.read("joint_results")
        d["results"]["one"]["together"]["covariance"][0][1]+=.01
        with self.assertRaises(ValueError):
            c.probability(d)
    def test_negative(self):
        d=c.read("bound_glance")
        d["results"]["models"]["BoundChild"]["false_action"]=0
        with self.assertRaises(ValueError):
            c.proposals(d,[d["results"]])
    def test_digit(self):
        d=c.read("nine_mnist_results")
        d["arms"]["scan_theta.base"]["true_by_pred_then_reject"][0][0]+=1
        with self.assertRaises(ValueError):
            c.vision(d,10000,"nine")
