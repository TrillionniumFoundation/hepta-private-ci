import unittest
from .report import read,root,HERE,json,F


class Check(unittest.TestCase):
    def test_scope(self):
        v = read()
        old = json.loads((HERE/"../direct_poll_floor/results.json").read_bytes())
        self.assertEqual(v["prior"],root(old))
        base = old["panels"]["original/old"]
        self.assertEqual(v["threshold"],base["delays"]["0"]["live1"]["bound"])
        self.assertEqual(v["records"]["policy/0"]["net"],base["delays"]["0"]["live1"]["policy"])
        self.assertEqual(len(v["records"]),39)
        self.assertEqual(set(map(F,v["records"]["local"]["net"])),{-v["price"]})

    def test_invoices(self):
        report = read()
        for item in report["records"].values():
            obs = item["observation"]
            for a,b in (("log","bill"),("bill","lag")):
                for x,y in zip(obs[a]["miss"],obs[b]["miss"],strict=True):
                    self.assertLessEqual(F(x),F(y))
            for category in obs.values():
                B = F(category["worst"])
                risk = map(F,report["risks"])
                for alpha,k,c in zip(risk,category["repetitions"],category["costs"],strict=True):
                    if k is None:
                        self.assertEqual(B,1)
                        self.assertIsNone(c)
                    else:
                        self.assertLessEqual(B**k,alpha)
                        self.assertGreater(B**(k-1),alpha)
                        self.assertEqual(F(c["gross"]),report["price"]*(F(c["bytes"])+F(c["rounds"])))
                        self.assertEqual(F(c["prepaid"]),k*report["price"]*item["maximum"])
                        self.assertGreaterEqual(F(c["prepaid"]),F(c["gross"]))
