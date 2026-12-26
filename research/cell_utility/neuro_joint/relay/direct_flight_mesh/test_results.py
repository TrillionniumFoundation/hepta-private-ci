from unittest import TestCase
import json
from ..direct_flight.simulator import digest
from .run import HERE,lock,LOGICAL,SUPPORT,PHASE
from .report import panel,timer


class Recorded(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_bytes())
        cls.old = json.loads((LOGICAL/"results.json").read_bytes())
        cls.shared = json.loads((SUPPORT/"results.json").read_bytes())

    def test_sources(self):
        self.assertEqual(self.data["source"],lock())
        self.assertEqual(self.data["logical"],digest(self.old))
        self.assertEqual(self.data["carry"],digest(self.shared))
        self.assertEqual(self.data["phase"],digest(json.loads((PHASE/"results.json").read_bytes())))

    def test_ledger(self):
        for role in ("original","exchanged"):
            now = self.data[role]["observed"]
            self.assertEqual(len(now["panels"]),17)
            for j,rows in enumerate(now["panels"]):
                self.assertEqual(len({k["states"] for k in rows.values()}),1)
                for key,r in rows.items():
                    self.assertEqual(self.old[role]["observed"]["rows"][j]["values"][key],r["counts"])
                    base = self.shared[role]["observed"]["panels"][j]["local"]
                    sale = r["sales"]
                    self.assertEqual(len(sale),r["counts"][0])
                    self.assertEqual(r["total"][0],base[8]+r["counts"][10])
                    self.assertEqual(r["total"][1],7*(8+2*144+1)+r["counts"][7])
                    self.assertEqual(sum(r["rewards"]),8000*len(sale))
                    self.assertEqual(r["phases"]["finish"],[14,7,0,0])
                    endpoints = sum(int(e%8!=0)+(mask>>1).bit_count() for e,mask in sale)
                    self.assertEqual(r["counts"][6:8],[18*endpoints,5*endpoints])
            for key in now["rules"]:
                report = panel(now["panels"][1:],key,now["fields"])
                self.assertEqual(sum(report["wait"]),report["cost"]["hit"])
                self.assertEqual(report["sessions"],16*(3080+14))

    def test_clock(self):
        for i,f in enumerate(("time.json","time_repeat.json")):
            data = json.loads((HERE/f).read_bytes())
            self.assertEqual(data["reverse"],i)
            for role in ("original","exchanged"):
                for key,rows in data[role]["rows"].items():
                    self.assertEqual(len(rows),17)
                    for row in rows:
                        self.assertEqual(sum(row[:5]),row[5])
                        self.assertEqual(sum(row[6:8]),row[8])
                        self.assertTrue(all(x>=0 for x in row))
                        self.assertGreater(row[9],0)
                    self.assertGreater(timer(data[role],key)["exchange_wall"],0)
