from unittest import TestCase
from .report import read
from .run import digest,lock


class Results(TestCase):
    def test_results(self):
        old = read("../direct_flight_prior/results")
        data = read()
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["previous"],digest(old))
        for name in ("original","exchanged"):
            for p,q in zip(data[name],old[name],strict=True):
                self.assertEqual(p["mean"],p["normalized"])
                for rule,methods in p.items():
                    base = q["profiles"][rule]
                    for codec,row in methods.items():
                        d = dict(zip(data["fields"],row,strict=True))
                        self.assertEqual(d["sales"],base["sales"]-d["lost"]+d["recovered"])
                        self.assertEqual(d["slack"],d["debit"]-d["up"]-d["down"])
                        self.assertGreaterEqual(d["slack"],0)
                        self.assertLessEqual(d["debit"],336)
                        self.assertLessEqual(d["background"],511)
                        self.assertLessEqual(d["sales"],d["transmitted"])
                        self.assertLessEqual(d["transmitted"],d["pre"])
                        self.assertLessEqual(d["pre"],base["pre"])
                        self.assertEqual(5*d["grants"],18*d["writes"])
                        self.assertEqual(d["net"],1000*d["sales"]-d["up"]-d["down"]-d["fee"]-d["grants"])
                        self.assertEqual(d["net8"],d["net"]-8*d["writes"])
                        self.assertEqual(d["net32"],d["net"]-32*d["writes"])
                        if codec=="legacy":
                            for key in ("net","net8","net32","background","up","down","sales","writes"):
                                self.assertEqual(d[key],base[key])
                        if codec in ("legacy","escape"):
                            self.assertEqual(d["lost"]+d["recovered"]+d["moved"],0)
                            self.assertEqual(d["rounded"]+d["outside"],0)
                        if codec in ("short","upper50","upper100"):
                            cost = 3 if codec=="short" else 2
                            self.assertEqual(d["up"]+d["down"],cost*d["records"])
