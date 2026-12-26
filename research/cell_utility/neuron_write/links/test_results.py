import json
from pathlib import Path
import unittest

from .choose import solve

HERE = Path(__file__).parent


class Audit(unittest.TestCase):
    def test_plan(self):
        x = json.loads((HERE/"results.json").read_bytes())
        y = json.loads((HERE/"refined.json").read_bytes())
        lo,hi,calls = ([[0]*54 for _ in range(54)] for _ in range(3))
        for rec,b in zip(x["cases"],y["edges"],strict=True):
            i,j = rec["src"],rec["dst"]
            self.assertTrue(0<=rec["lower"]<=b<=rec["upper"])
            self.assertFalse(calls[i][j])
            lo[i][j],hi[i][j],calls[i][j] = rec["lower"],b,rec["uses"]
        self.assertEqual(y["upper"],sum(map(sum,hi)))
        self.assertEqual(x["lower"],sum(map(sum,lo)))
        self.assertEqual(sum(map(sum,calls)),260)
        self.assertEqual(sum(calls[i][i] for i in range(54)),5)
        self.assertEqual(y["limit"],x["cap"])
        for name,v in y["summary"].items():
            symmetric = name=="mutual"
            lower = solve(lo,y["limit"],symmetric)
            self.assertEqual(lower,x["solutions"][name]["required"])
            self.assertEqual(lower["count"],23)
            self.assertEqual(solve(hi,y["limit"],symmetric)["count"],23)
            self.assertTrue(v["proved"])
            cut = set(map(tuple,lower["cut"]))
            self.assertEqual(len(cut),v["count"])
            if symmetric:
                cut |= {(j,i) for i,j in cut}
            self.assertTrue(all(i!=j for i,j in cut))
            self.assertEqual(sum(calls[i][j] for i,j in cut),v["removed"])
            for i in range(54):
                cost = sum(t for j,t in enumerate(hi[i]) if (i,j) not in cut)
                self.assertEqual(cost,v["after"][i])
                self.assertLessEqual(cost,y["limit"])
