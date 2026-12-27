from fractions import Fraction as F
from collections import defaultdict
from .report import read,HERE,root,json
from .count import BOUND
import unittest


class Check(unittest.TestCase):
    def test_channel(self):
        v = read()
        self.assertEqual(v["prior"],root(json.loads((HERE/"../direct_poll_sequence/results.json").read_bytes())))
        for name,row in v["channels"].items():
            self.assertEqual(row["frequencies"],[[1,4,0]]+([[0,3,2]] if name=="H" else [[0,4,1]])*4)

    def test_backward(self):
        # Independent backward recursion with integer scaling over all states.
        for risk,item in read()["cases"].items():
            n = item["bound"]
            offset = item["tested"][-1]["offset"]
            row = item["witness"]
            self.assertEqual(n,item["achieved"])
            self.assertLess(BOUND**n,F(risk)**15)
            self.assertGreaterEqual(BOUND**(n-1),F(risk)**15)
            v = [1]*(4*n+1)
            h = [0]*(4*n+1)
            for i in range(n,0,-1):
                a,b = [],[]
                for k in range(4*(i-1)+1):
                    mode = int(k*15-19*i<offset)
                    a.append(v[k+4]*144+v[k+mode]*(604-7*mode))
                    b.append(h[k+4]+4*h[k+mode]+mode*5**(n-i+1))
                v,h = a,b
            self.assertEqual(F(v[0],755**n),F(row["risk"]))
            self.assertEqual(F(h[0],5**n),F(row["strong"]))
            self.assertLessEqual(F(row["risk"]),F(risk))
            self.assertGreater(F(row["net"]),0)
            self.assertEqual(F(row["spent"])+F(row["net"]),row["local"])
