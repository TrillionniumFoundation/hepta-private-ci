from unittest import TestCase
import json
from ..direct_flight.simulator import digest
from .run import HERE,PHASE,ROLES,KEYS,METHODS,EVENTS,LIMITS,lock
from .wire import WIDTH
from .funding import FIELDS


class Recorded(TestCase):
    def test_limits(self):
        data,prior = [json.loads((d/"results.json").read_bytes()) for d in (HERE,PHASE)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["phase"],digest(prior))
        self.assertEqual(data["fields"],list(FIELDS))
        for role in ROLES:
            for key in KEYS:
                for view in ("clock","sizes"):
                    for method in METHODS:
                        rows = data[role][key][view][method]
                        for label in ("fit","old"):
                            a,b,c,d = [rows[name][label] for name in WIDTH]
                            for field in ("worst","fixed"):
                                for status,implicit,explicit,gross in zip(a[field],b[field],c[field],d[field],strict=True):
                                    self.assertLessEqual(implicit,status)
                                    self.assertLessEqual(implicit,explicit)
                                    self.assertLessEqual(explicit,gross)
                                    self.assertEqual(status%11,0)

    def test_reconstructed(self):
        data = json.loads((HERE/"results.json").read_bytes())
        for role in ROLES:
            for method in METHODS:
                for contract,w in WIDTH.items():
                    rows = data[role]["matched"]["clock"][method][contract]["fit"]
                    largest,phase = max(rows["worst"]),rows["witness"][0]
                    self.assertEqual(rows["worst"][phase],largest)
                    self.assertEqual(rows["witness"][1],largest)
                    self.assertEqual(sorted(rows["witness"][2]),list(range(16)))
                    for values in rows["zero"].values():
                        for b,row in zip((*LIMITS,rows["worst"][0]),values,strict=True):
                            g,a,d,f,c,h,u,low,end,miss,money,change = row
                            self.assertEqual(g,c+h-u)
                            self.assertEqual(end,b+c-u)
                            self.assertEqual(u,a*(10+w))
                            self.assertEqual(change,g-values[-1][0])
                            self.assertLessEqual(f,a)
                            self.assertGreaterEqual(low,0)
                            self.assertGreaterEqual(money,miss)
                            if b>=rows["worst"][0]:
                                self.assertEqual(d,0)
                            if b<10+w:
                                self.assertEqual(a,0)
