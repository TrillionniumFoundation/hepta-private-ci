from unittest import TestCase

from . import evaluate as e


class Payoff(TestCase):
    def test_checks(self):
        self.assertEqual(e.group([1,2,3],[True,False,True]),dict(yes="2",no="2"))
        self.assertEqual(e.group([1],[False]),dict(yes=None,no="1"))
        self.assertEqual(e.bytes_sent("main"),282)
        self.assertEqual(e.bytes_sent("known"),0)
        self.assertEqual(e.bytes_sent("random_15"),90)
        self.assertRaises(ArithmeticError,e.bytes_sent,"community_15")

    def test_harm(self):
        size = e.P*e.t.PANELS
        first = [0]*size
        first[0] = 512
        first[1] = 511
        result,values = e.score("main",first,[e.F(-1)]*size,[False]*size)
        self.assertEqual(result["errors"],2)
        self.assertEqual(result["negative"],1)
        self.assertEqual(result["error_panels"],1)
        self.assertEqual(sum(values),-1)

    def test_no_switch(self):
        trials = []
        for k in range(e.t.PANELS):
            profile,order = e.t.setup("toy",e.t.ONE,k)
            selected = dict(records={name:dict(first=[0]*e.P) for name in e.p.ALL},
                            gate=[False]*e.P,packets=e.P*47,payload=e.P*47*6)
            trials.append(dict(binding=e.t.digest(profile,order),cost={},teachers=[e.P*e.N],selected=selected))
        def table(rate,size):
            return [e.F(0)]*28+[e.old.gain(rate,size)]
        out = e.evaluate("toy",e.t.ONE,trials,table)
        self.assertFalse(out["passed"])
        self.assertEqual(out["admitted"],0)
