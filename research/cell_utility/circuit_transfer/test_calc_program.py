from fractions import Fraction as F
from pathlib import Path
from collections import Counter
import os
import json
import unittest
import calc_program as c


class Programs(unittest.TestCase):
    def test_rebinding(self):
        f = c.features("Three tins and 8 jars cost $5 each")
        self.assertEqual(f.values,(3,8,5))
        z = c.compile_trace(f,"<<3+8=11>> <<11*5=55>>",F(55))
        self.assertEqual(z,(("+",("x",0),("x",1)),("*",("r",0),("x",2))))
        h = c.features("Six tins and 11 jars cost $2 each")
        self.assertEqual(f.terms,h.terms)
        self.assertEqual(c.execute(z,h.values),34)

    def test_static_units(self):
        f = c.features("15 and 7")
        z = c.compile_trace(f,"<<(15+7)/2=11>>",F(11))
        self.assertEqual(c.execute(z,(F(3),F(2))),F(5,2))
        self.assertEqual(c.final("answer\n#### -1,240.50"),-F(2481,2))
        self.assertEqual(c.lesson(f,"<<15+7=22>>\nA: 23",F(22),True)[1],"unverified")

    def test_prune(self):
        f = c.features("5 6")
        z = c.compile_trace(f,"<<5*6=30>><<5+6=11>>",F(11))
        self.assertEqual(len(z),1)
        self.assertEqual(c.execute(z,(F(1),F(2))),3)

    def test_reject(self):
        for bad in ("1 2","x(2)","2**3","7+","(1+2","2(2)","()","1.2.3","x","1,1","2+*4","--4"):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                c.postfix(bad)
        for bad in ("<<9+3=11>>","<<9+2=11>>","<<8+3=10>>","<<11=11>>","<<8+3=11>><<","<<8/0=1>>"):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                c.compile_trace(c.features("8 3"),bad,F(11))
        for ref in [("r",0),("x",2),("x",-1),("c",19),("x",True),("t",1)]:
            with self.subTest(ref=ref),self.assertRaises(ValueError):
                c.read(ref,(F(8),F(3)),[])

    @unittest.skipUnless(os.getenv("ARITHMETIC_ROOT"),"public files")
    def test_training(self):
        data = c.data(Path(os.environ["ARITHMETIC_ROOT"]))
        count = Counter()
        for line in data["train"]:
            item = json.loads(line)
            f = c.features(item["question"])
            p,reason = c.lesson(f,item["answer"],c.final(item["answer"]))
            count[reason] += 1
            if p:
                self.assertEqual(c.execute(p,f.values),c.final(item["answer"]))
        self.assertEqual(sum(count.values()),7473)
        self.assertGreater(count["ok"],5000)


if __name__=="__main__":
    unittest.main()
