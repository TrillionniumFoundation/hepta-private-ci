import unittest
import numpy as np

from .copying import Context
from .readout import evaluate_one,bootstrap
from .values import vector,DIM,literal,predict


def context():
    return Context((("SYSTEM","offer A"),("USER","pick b")),
                   (("api","old",(("key","a"),)),),())


def model(tie=False):
    w = np.zeros((DIM,3),dtype=np.int64)
    if not tie:
        w[-1,1] = 1
    return (dict(key={("b",):8,("a",):13}),dict(key=[("a",),("b",)]),dict(key=w))


class Values(unittest.TestCase):
    def test_literal(self):
        choices = {("a",):5,("b",):7,("a","b"):11}
        self.assertEqual(literal([("b","a","b")],choices),("a","b"))
        self.assertEqual(literal([("b","a")],choices),("a",))
        self.assertEqual(literal([("b",),("a","b")],choices),("b",))
        self.assertIsNone(literal([("abc",)],choices))

    def test_priority(self):
        p = predict(context(),"api","book",["key","unused"],model())
        self.assertEqual(p["key"],dict(backoff=("a",),primary=("b",),ridge=("b",),
                                       carry_ridge=("a",),literal=("b",)))
        self.assertEqual(set(p["unused"].values()),{None})
        q = predict(context(),"api","book",["key"],model(tie=True))
        self.assertIsNone(q["key"]["ridge"])
        self.assertEqual(q["key"]["primary"],("b",))

    def test_hidden_values(self):
        c = context()
        a = evaluate_one(c,("api","book",(("key","a"),)),model())
        b = evaluate_one(c,("api","book",(("key","b"),)),model())
        self.assertEqual(a["key"]["primary"],(True,False))
        self.assertEqual(b["key"]["primary"],(True,True))
        self.assertEqual(vector(c,"api","book").shape,(449,))
        self.assertEqual(vector(c,"api","book")[-1],1.)

    def test_bootstrap(self):
        a = np.linspace(.1,.7,20)
        r = bootstrap(dict(backoff=a-.1,primary=a,literal=a),123)
        self.assertTrue(r["backoff"]["passed"])
        self.assertFalse(r["literal"]["passed"])
