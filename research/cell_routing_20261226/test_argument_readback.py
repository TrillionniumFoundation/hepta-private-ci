import unittest

import numpy as np

from argument_eval import diagnose
from argument_lex import Field,parse
from argument_roundtrip import canonical,pack
from argument_stage import emit
from test_argument import example


class Requests(unittest.TestCase):
    def test_serialization(self):
        f = Field("city","open",None,(),0,frozenset(),False)
        rows = emit([parse("I am near Madrid")],[f])
        pair = "A","Book"
        correct = rows[0][1].index("Madrid")
        for i in (0,correct):
            req,valid,empty = pack(pair,rows,[i])
            target = canonical("A",**{"method":"Book","parameters":{"city":"Madrid"} if i else {}})
            self.assertEqual((req,valid,empty),(target,i!=0,i==0))
        with self.assertRaises(ValueError):
            pack(pair,rows,[-1])
        self.assertEqual(pack(pair,[],[]),(canonical(*pair,{}),True,True))

    def test_diagnosis(self):
        d,_ = example(pred=1)
        a,t = diagnose(d,np.array([1]),d.target)
        self.assertEqual(a["scores"]["given"]["perfect"],1)
        self.assertEqual(a["scores"]["routed"]["perfect"],0)
        self.assertEqual(a["emissions"]["invalid"],0)
        self.assertEqual(a["emissions"]["wrong_method_or_extra"],1)
        b,t = diagnose(d,np.array([0]),d.bound[:-1])
        self.assertEqual(b["requests"]["all"]["invalid"],1)
        self.assertEqual(b["bound"]["routed"]["exact"],1)
        self.assertEqual(b["scores"]["routed"]["exact"],0)
        c,t = diagnose(d,np.array([-1]),d.target)
        self.assertEqual(c["emissions"]["issued"],0)
        self.assertEqual(c["scores"]["routed"]["perfect"],0)


if __name__=="__main__":
    unittest.main()
