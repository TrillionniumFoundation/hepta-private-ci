import json
import unittest
from .changes1851 import HERE,coordinator


class Followup(unittest.TestCase):
    def setUp(self):
        self.x=json.loads((HERE/"changes1851.json").read_bytes())

    def test_blobs(self):
        for k,counts in (("hepta",[514,337,8332654,159,0]),("chain",[125,116,741415,33,0])):
            self.assertEqual([sum(row.get(n,0) for row in self.x[k].values())
                              for n in ("paths","read","bytes","json","invalid_json")],counts)

    def test_windows(self):
        x=self.x["windows"]
        self.assertEqual(x["count"],512*122880+64*240)
        self.assertLess(x["formal"],0.001)
        self.assertGreater(x["lower_power"],0.97)
        for scope,strong,errors in (("window",127,0),("shared",73,26)):
            y=x["by"][scope]
            self.assertEqual((y["strong"],y["full_boundary"]),(strong,errors))

    def test_choices(self):
        w=self.x["weekly"]
        self.assertEqual(w["dev"][1],w["chosen"])
        self.assertNotEqual(w["chosen"],w["final"][1])
        self.assertEqual([w["saved"],w["extra"],w["hits"]],[13604890,2449132,-22])
        s=self.x["dispatch"]
        for k in ("bp","newton"):
            q,x,f=s["deltas"][k]["prior"]
            self.assertTrue(q<0 and x>0 and f>0)
        self.assertTrue(all(c<h for c,h in s["ns"]))

    def test_count_archives(self):
        self.assertEqual(self.x["coordinator"]["bytes"],2622683015)
        z=dict(results={i:dict(files=1,bytes=2,archive=i) for i in range(3)})
        r=dict(receipts=dict.fromkeys("abc",z),totals=dict(files=9,bytes=18))
        self.assertRaises(ValueError,coordinator,r,dict(counts=[32768],draws=32768))
