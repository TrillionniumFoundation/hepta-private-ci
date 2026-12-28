import copy
import unittest
from unittest.mock import patch
import numpy as np

from ..freeze import project,empty_audit
from .events import batches,parse,tokens,lexical
from .fit import solve,STRUCTURE,LEXICAL,Q
from .scoring import metrics,record,compare,run


def fixture():
    def user(s):
        return dict(speaker="USER",utterance=s)
    def system(*actions):
        return dict(speaker="SYSTEM",frames=[dict(service_call=dict(method=k)) for k in actions])
    return dict(dialogue_id="one",turns=[user("A a B"),system("get_a","get_b"),
         user("B!"),system(),user("again"),system("invoke_x")])


class Events(unittest.TestCase):
    def test_alignment(self):
        rows,extra,_,skipped,multi = parse(fixture())
        self.assertEqual([len(rows),len(extra),skipped,multi],[3,2,0,1])
        self.assertEqual([v[-1] for v in rows],[1,0,1])
        messages = []
        for name,count in [("get_a",2),("",0),("invoke_x",1)]:
            messages.append(dict(role="user"))
            if count:
                messages.append(dict(role="assistant",tool_calls=[dict(name=name)]*count))
                messages.extend([dict(role="tool")]*count)
            messages.append(dict(role="assistant"))
        expected = list(project(dict(messages=messages),empty_audit()))
        observed = [(a,c) for a,b,c in [rows[0],extra[0],rows[1],rows[2],extra[1]]]
        self.assertEqual(observed,expected)

    def test_causal(self):
        before = fixture()
        right = copy.deepcopy(before)
        right["turns"][1]["frames"] = []
        right["turns"][2]["utterance"] = "abcdef"
        a,b = [batches([d])[0] for d in [before,right]]
        self.assertTrue(np.array_equal(a.features[0],b.features[0]))
        self.assertNotEqual(a.answers[0,1],b.answers[0,1])
        self.assertFalse(np.array_equal(a.features[1],b.features[1]))
        self.assertEqual(a.features[0,13],0)
        self.assertEqual(a.features[1,13],1)

    def test_tokens(self):
        self.assertTrue(np.array_equal(lexical(tokens("A b A.")),lexical(tokens("B a"))))
        self.assertEqual(len(tokens("x "*128)),64)
        self.assertTrue(np.isclose(np.linalg.norm(lexical(["a","b"])),1))
        self.assertEqual(np.count_nonzero(lexical([])),0)

    def test_bias_and_ties(self):
        b,e,_,_,_ = batches([fixture()])
        pred = np.array([[0,Q],[0,0],[Q,0]])
        a,c,s = metrics(b,e,pred,np.array([[Q,0],[Q,0]]),1)
        row = record(a,c,s)
        self.assertAlmostEqual(row["hit"],1/3)
        self.assertAlmostEqual(row["biased_hit"],3/5)
        self.assertEqual([row[k] for k in ["tp","tn","ties","fp","fn"]],[1,0,1,0,1])

    def test_penalty(self):
        b = batches([fixture()])[0]
        h = b.features.T@b.features
        g = b.features.T@b.answers
        for cols in [STRUCTURE,LEXICAL]:
            w = solve(h,g,cols)
            self.assertFalse(w[np.setdiff1d(np.arange(321),cols)].any())
            self.assertLess(abs((h[np.ix_(cols,cols)]+4*np.eye(len(cols)))@(w[cols]/Q)
                                -g[cols]).max(),1e-5)

    def test_contrasts(self):
        a = np.ones((16,3))
        r = compare(dict(exact=a,parent=a,joint_127=a*.5,structure=a,words=a*.6),
                    np.arange(16)%4)
        self.assertFalse(r["exact__parent"]["passed"])
        self.assertEqual(r["joint_127__words"]["delete_file_point_fail"],4)


class Gate(unittest.TestCase):
    def test_drift(self):
        with patch("pathlib.Path.read_bytes",return_value=b'{}'), \
             patch(__package__+".scoring.baseline",return_value=(None,None,None)), \
             patch(__package__+".scoring.learn",return_value=(None,None,None,{"edited":True})), \
             patch(__package__+".scoring.score") as scoring:
            with self.assertRaises(ValueError):
                run(None,None,None)
            scoring.assert_not_called()
