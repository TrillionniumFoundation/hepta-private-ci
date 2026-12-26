import json
from unittest import TestCase
from ..direct_flight.simulator import digest
from .run import HERE,lock,MESH
from .report import summary


class Recorded(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_bytes())
        cls.reference = json.loads((MESH/"results.json").read_bytes())

    def test_lock(self):
        self.assertEqual(self.data["source"],lock())
        self.assertEqual(self.data["mesh"],digest(self.reference))

    def test_cash_and_sales(self):
        for role in ("original","exchanged"):
            old = self.reference[role]["observed"]["panels"]
            observed = self.data[role]["observed"]
            self.assertEqual(len(observed["panels"]),17)
            self.assertEqual(self.data[role]["physical"],self.reference[role]["physical"])
            for before,panel in zip(old,observed["panels"],strict=True):
                self.assertEqual(panel.keys(),before.keys())
                for key,profiles in panel.items():
                    self.assertEqual(len(profiles),1+int(key!="gate"))
                    sales = before[key]["sales"]
                    for mode,rows in profiles.items():
                        self.assertEqual(len(rows),8)
                        for i,values in enumerate(rows):
                            r = dict(zip(observed["fields"],values,strict=True))
                            self.assertEqual(r["awards"],sum(m>>i&1 for e,m in sales))
                            self.assertEqual(r["lost"],r["awards"]-r["saved"]+r["other_lost"])
                            self.assertEqual(len(sales)-r["lost"]+r["gained"],r["hit"])
                            self.assertGreaterEqual(r["redirected"],r["saved"])
                            self.assertLessEqual(r["wasted"],r["inquiries"])
                            self.assertEqual(r["setup"],14*int(mode=="declared"))
                            if mode=="declared" or i==0:
                                self.assertEqual(r["wasted"],0)
                            self.assertEqual(r["writes"]*18,r["control"]*5)
                            wire = sum(values[11:16])
                            self.assertEqual(r["gross"],1000*r["hit"]-wire)
                            for f,k in ((0,"net"),(8,"net8"),(32,"net32")):
                                expected = r["gross"]-r["setup"]-f*(r["writes"]+r["setup"])
                                self.assertEqual(r[k],expected)
            for key,profiles in observed["panels"][0].items():
                for mode in profiles:
                    report = summary(observed["panels"][1:],old[1:],observed["fields"],key,mode)
                    self.assertEqual(len(report["table"]),8)
                    self.assertEqual(report["exposure"],sum(p[key]["counts"][0]+p[key]["counts"][1]
                                                            for p in old[1:]))
