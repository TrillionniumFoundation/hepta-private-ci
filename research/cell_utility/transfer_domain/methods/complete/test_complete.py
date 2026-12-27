from collections import Counter
import unittest

import numpy as np
from prefix import Q
from .model import arguments,Context,predict_file
from .score import mark,targets,uncertainty,MAIN


def mock_data():
    cat = {("A","m"):(frozenset({"z"}),frozenset({"y","x"})),
           ("B","s"):(frozenset(),frozenset())}
    gate = np.zeros((3649,2),dtype=np.int64)
    gate[-1,1] = Q
    w = np.zeros((3905,2),dtype=np.int64)
    w[-1] = [Q,0]
    table = {"C":np.eye(2),"CM":np.eye(2)}
    parts = (list(cat),list(cat),table,gate,dict(transition=w))
    support = Counter({("m","x"):1,("m","y"):2}),Counter(m=4)
    values = dict(x={("add",):7},y={("edit",):10}),{},{}
    return parts,values,support,cat


def item(text,key):
    return dict(dialogue_id="a",turns=[dict(speaker="USER",utterance="add"),dict(
        speaker="SYSTEM",utterance=text,frames=[dict(service="T",
            service_call=dict(method="hidden",parameters={key:text}))])])


class Full(unittest.TestCase):
    def test_current_action_cannot_affect_prediction(self):
        a,b = item("edit","hint"),item("ignored","another")
        c = item("other","key")
        c["turns"][1]["frames"] = []
        self.assertNotEqual(list(targets(a)),list(targets(b)))
        self.assertEqual(list(targets(c)),[None])
        p,_,_ = predict_file([a,b,c],*mock_data())
        self.assertEqual(p[0],p[1])
        self.assertEqual(p[0],p[2])

    def test_keys_and_reset(self):
        _,v,s,c = mock_data()
        h = Context((("USER","add"),("SYSTEM","edit"),("USER","go")),(),())
        x = arguments(("A","m"),h,0,v,s,c)
        self.assertEqual(set(x["required","primary"]),{"z"})
        self.assertEqual(set(x["support","literal"]),{"y","z"})
        self.assertEqual(set(x["recent","literal"]),{"x","z"})
        self.assertEqual(set(x["all","literal"]),{"x","y","z"})
        self.assertIsNone(x["required","primary"]["z"])
        self.assertEqual(set(arguments(("A","m"),h,1,v,s,c)["recent","literal"]),{"z"})

    def test_priority(self):
        t = Counter()
        a,b = ("A","B"),("B","C")
        v = {"x":("one",)}
        missing = dict(x=None)
        self.assertTrue(mark(t,None,None,None,{}))
        self.assertTrue(mark(t,a,{},a,{}))
        self.assertFalse(mark(t,a,missing,None,{}))
        self.assertFalse(mark(t,None,None,a,v))
        self.assertFalse(mark(t,b,missing,a,v))
        self.assertFalse(mark(t,a,{},a,v))
        self.assertFalse(mark(t,a,missing,a,v))
        self.assertFalse(mark(t,a,dict(x=("other",)),a,v))
        self.assertEqual([t[k] for k in ("reply","extra","miss","wrong_method","wrong_keys",
                            "missing_value","wrong_value","full")],[1]*8)
        self.assertEqual(t["incomplete"],3)
        self.assertEqual(t["complete_proposals"],3)

    def test_contrasts(self):
        c = np.array([.1,.3,.8])
        t = uncertainty({MAIN:c,"guard_required_primary":c,"guard_all_primary":c-.01,
                         "guard_recent_literal":c+.01})
        self.assertTrue(t["guard_all_primary"]["passed"])
        self.assertFalse(t["guard_required_primary"]["passed"])
        self.assertFalse(t["guard_recent_literal"]["passed"])
