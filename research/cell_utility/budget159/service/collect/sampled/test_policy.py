from unittest import TestCase
from .owner import H,N,CASES,STAMPS,complete
from .policy import analyze


class Observed(TestCase):
    def test_clear(self):
        for high in (0,1):
            row=[[0,N*(1-high),N*high,0],[0,0],[n*high for n in STAMPS]]
            v=analyze([{k:row for k in CASES} for _ in range(5)])
            for x in v["report"].values():
                self.assertEqual(x["test"],[2*high-1]*6)
                self.assertEqual(x["direct"],x["test"])

    def test_payment(self):
        row=[[350,0,N-350,0],[350,2760],[n//2 for n in STAMPS]]
        d=[{k:row for k in CASES} for _ in range(5)]
        r=analyze(d)
        self.assertEqual(r["schedule"][0],{k:H-3110 for k in CASES})
        e=[{k:[0,H-3110] for k in CASES} for _ in range(5)]
        self.assertEqual(analyze(d,e)["report"]["strong"]["test"],[1]*6)
        self.assertRaises(ValueError,analyze,d,e+[{}])
        self.assertRaises(ValueError,analyze,d,e[:-1])
        self.assertRaises(ValueError,analyze,d[:4])
        self.assertRaises(ValueError,complete,"ca"*32,1,{"strong":H+1})
