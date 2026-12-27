from collections import Counter
import unittest
from . import actions as a,score

def call(name,index):
    return dict(role="assistant",tool_calls=[dict(name=name,id=index)])

def slot(index,role="assistant"):
    return dict(role="tool",id=index,requestor=role)


class Telecom(unittest.TestCase):
    def test_visibility(self):
        seen = []
        def predictor(k,raw):
            seen.append((k,raw))
            return 1
        first = [dict(role="user"),call("get_customer_by_phone","a"),
                 dict(role="user",tool_calls=[{}]),slot("x","user"),slot("a")]
        later = [dict(role="assistant")]
        meter = Counter()
        self.assertEqual(a.src.stream(first+later,"lookup",predictor,meter),[(1,0)])
        self.assertEqual(seen,[(44,bytes((0,2,1,32)))])
        second = [call("transfer_to_human_agents","b")]
        self.assertEqual(a.src.stream(first+second,"lookup",predictor,meter),[(1,3)])
        self.assertEqual(seen[-1],seen[0])
        self.assertEqual(meter["incomplete"],1)
        self.assertEqual(a.src.stream(first,"profile",predictor,meter),[])
        self.assertEqual(seen[-1][0],332)
        self.assertEqual(meter["terminal"],1)

    def test_parallel(self):
        name = "get_customer_by_id"
        batch = dict(role="assistant",tool_calls=[dict(name=name,id=i) for i in [0,1]])
        seen = []
        def predict(k,b):
            seen.append(b)
            return 1
        records = [batch,slot(1),slot(0),dict(role="user"),dict(role="assistant")]
        counters = Counter()
        self.assertEqual(a.src.stream(records,"lookup",predict,counters),[])
        self.assertEqual(counters["interrupted"],1)
        self.assertEqual(seen,[bytes([3,2,33,32])])
        with self.assertRaises(ArithmeticError):
            a.src.stream([batch,slot(0),slot(0)],"lookup",predict,counters)
        with self.assertRaises(ValueError):
            a.src.stream([call("other",None)],"lookup",predict,counters)

    def test_score(self):
        data = [([1]*10,2),([1]*10,0)]
        rec = score.task(data,{"1/three":(1,1,0)})
        x = score.evaluate({"q":rec})
        self.assertEqual(x["metrics"][score.PRIMARY][0],1.5)
        self.assertFalse(x["decision"]["strong"])
