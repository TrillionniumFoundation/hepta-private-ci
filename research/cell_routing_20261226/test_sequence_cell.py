"""Strict x86-64 build checks plus archived evidence mutations."""
from pathlib import Path
import random
import tempfile
import unittest

from sequence_cell import (BOS,EMBED,HEAD,JOINT,SCORE,GENERATE,MODEL,build,encode,initial)
import sequence_check as check
from sequence_qualify import reject_cases
from sequence_reference import compare,scalar


class Kernel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.model,cls.proof = build(Path(cls.tmp.name)/"experiment")

    def test_requests(self):
        self.assertEqual(reject_cases(self.model),28)

    def test_shared_inputs(self):
        for seed in (2801,2802,2803):
            x = initial(seed)
            for symbol in (0,6,26,27,28):
                for mode in (HEAD,JOINT,SCORE):
                    seq = list(encode([symbol]*5,seed%4))
                    args = x,mode,seq,.01 if mode else 0.
                    got = self.model.process(*args,limit=3)
                    expected = scalar(*args)
                    self.assertEqual(got[0],expected[0])
                    self.assertLess(max(compare(got,expected).values()),1e-10)
                    self.assertEqual(got[0][:8*EMBED]==x[:8*EMBED],mode!=JOINT)

    def test_generation(self):
        rng = random.Random(54321)
        x = initial(2803)
        tape = [0.,.9999999999999999]+[rng.random() for _ in range(127)]
        a = self.model.process(x,GENERATE,tape)
        self.assertEqual(a,self.model.process(x,GENERATE,tape,limit=11))
        self.assertEqual(a[1][1][0],BOS)
        self.assertEqual(a[1][2:],self.model.process(x,GENERATE,tape[2:])[1])
        self.assertLess(max(compare(a,scalar(x,GENERATE,tape)).values()),1e-10)

    def test_uniform_cut(self):
        x = MODEL.pack(*([0.]*542))
        result = self.model.process(x,GENERATE,[0.,.5,.9999999])
        self.assertEqual([v[0] for v in result[1]],[0,15,29])

    def test_capacity(self):
        x = initial(2801)
        rows = [(0,1,1,2)]*4097
        self.assertEqual(self.model.process(x,JOINT,rows,.01),
                         self.model.process(x,JOINT,rows,.01,limit=190))


class Evidence(unittest.TestCase):
    def setUp(self):
        self.r = check.load("sequence_strict.json")
        self.epoch = self.r["runs"][0]["epochs"][0]

    def reject(self):
        with self.assertRaises(ValueError):
            check.check(self.r,"strict")

    def test_archive(self):
        self.assertEqual(check.check(self.r,"strict"),check.load("sequence_summary.json")["strict"])

    def test_weighting(self):
        self.epoch["dev"]["shared"]["languages"][1] -= .01
        self.reject()

    def test_no_change(self):
        self.epoch["state"] = self.r["initial"][0]["state"]
        self.reject()

    def test_count(self):
        self.r["runs"][0]["generation"][2]["steps"] = 251
        self.reject()

    def test_scope(self):
        self.r["active"] = True
        self.reject()

    def test_missing(self):
        self.r["runs"].pop(1)
        self.reject()

    def test_cross(self):
        other = check.load("sequence_strict.json")
        self.epoch["train"]["ns"] += 1
        check.replay(other,self.r)
        self.epoch["train"]["events"] = "0"*64
        with self.assertRaises(ValueError):
            check.replay(other,self.r)


if __name__=="__main__":
    unittest.main()
