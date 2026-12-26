import unittest

import numpy as np

from talk_eval import sign,steps


class TalkFeatures(unittest.TestCase):
    def test_delayed(self):
        a = [{"role":"user","text":"hello"},{"role":"assistant","apis":[{}],"text":"future"}]
        b = [{"role":"user","text":"hello"},{"role":"assistant","text":"different"}]
        a1,b1 = list(steps(a,False)),list(steps(b,False))
        self.assertEqual(a1[0][0],b1[0][0])
        self.assertEqual((a1[0][1],b1[0][1]),(1,0))
        self.assertEqual(list(steps(a+[{"role":"user","text":"unanswered"}],False)),a1)

    def test_adjacent(self):
        t = lambda text:dict(role="user",text=text)
        tail = [t("beta"),dict(role="assistant",text="done")]
        self.assertEqual(list(steps([t("alpha")]+tail,False)),list(steps(tail,False)))
        self.assertNotEqual(list(steps([t("alpha")]+tail,True)),list(steps(tail,False)))

    def test_type(self):
        for bad in (None,True,{},[1],["name"]):
            with self.assertRaises(ValueError):
                list(steps([dict(role="user",text="x"),dict(role="assistant",text="y",apis=bad)],False))
        with self.assertRaises(ValueError):
            list(steps([dict(role="assistant",text="y")],False))

    def test_symmetry(self):
        a = np.zeros(8,bool)
        b = np.ones(8,bool)
        self.assertEqual(sign(a,b)["p"],1/128)
        self.assertEqual(sign(a,b)["p"],sign(b,a)["p"])
        self.assertEqual(sign(a,a)["p"],1.)
