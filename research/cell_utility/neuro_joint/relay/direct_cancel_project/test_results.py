import json
from unittest import TestCase
from .run import HERE,lock
from .projection import AMOUNTS,ARMS


class Test(TestCase):
    def test_reports(self):
        previous = json.loads((HERE.parent/"direct_cancel_allowance/results.json").read_bytes())
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["choice"],json.loads((HERE/"selection.json").read_bytes())["choice"])
        self.assertEqual(data["choice"]["bills"],previous["choice"]["bills"])
        for k,row in data["evaluation"]["panels"].items():
            old = previous["evaluation"]["panels"][k]
            self.assertEqual(row["controls"],old["controls"])
            n = dict(all=688,unseen=325,side0=206,side1=119)[k.split("/")[-1]]
            cells = 16 if n==325 else 8
            for f,arms in row["faults"].items():
                for i,b in enumerate(AMOUNTS):
                    x,y,z = (arms[f"{m}/{i}"] for m in ARMS)
                    self.assertEqual(x,old["faults"][f]["floor/"+str(i)][:12])
                    for r in (x,y,z):
                        self.assertLessEqual(r[1],round(b*10**12))
                        self.assertEqual(sum(r[6:9]),cells)
                        self.assertEqual(sum(r[9:12]),cells)
                        self.assertEqual(r[2],x[2])
                        if i==0:
                            self.assertEqual(r[0],0)
                    self.assertLessEqual(abs(z[0]-y[0]-z[12]),1)
                    self.assertEqual(sum(z[14:17]),cells)
                    self.assertGreaterEqual(z[17],0)
                    self.assertEqual(sum(z[18:23]),n)
                    self.assertLessEqual(z[25],sum(z[21:23]))
                    self.assertLessEqual(z[26]+z[27],n)