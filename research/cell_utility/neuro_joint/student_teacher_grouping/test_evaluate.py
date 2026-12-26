from unittest import TestCase
from . import evaluate as e


class Evaluation(TestCase):
    def test_label_use(self):
        row = dict(members=bytes(j//16 for j in range(48)).hex())
        self.assertEqual(e.coherence(row,[j//16 for j in range(48)]),1)
        self.assertLess(e.coherence(row,[j%3 for j in range(48)]),e.F(1,3))

    def test_same_budget(self):
        local = dict(all="00"*48)
        entry = dict(members=bytes(j//16 for j in range(48)).hex(),leaders=[1]*3,points=0)
        groups = dict(request_0=[entry]*16,central=[entry]*16)
        scores = {0:dict(net=e.F(0),unclear=e.F(0)),1:dict(net=e.F(1),unclear=e.F(1))}
        tables = dict.fromkeys(e.d.CONDITIONS,scores)
        ref = dict.fromkeys(e.d.CONDITIONS,dict(fixed=0,unclear=0))
        old = dict.fromkeys(e.d.CONDITIONS,dict(mean=dict(probe_vs_fixed="-10")))
        result = e.evaluate(dict(local=local,groups=dict(all=groups)),"all","central",tables,ref,old)
        summary = result["layers"]["all"]["means"]
        self.assertEqual(summary["fixed_2048"],"2038")
        self.assertEqual(summary["random_2048"],"0")
        self.assertEqual(summary["vs_local"],"1")
