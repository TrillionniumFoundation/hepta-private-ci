from hashlib import sha256
import json
from unittest import TestCase

from .codec import METHODS
from .lock import HERE
from .replay import CLOCKS,KINDS,REPEATS,STAGES,schedule
from .report import expenses,profile,trials


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_text())

    def test_binding(self):
        source = json.loads((HERE/"source.json").read_text())
        self.assertEqual(source,self.data["source"])
        self.assertEqual(self.data["methods"],list(METHODS))
        self.assertEqual(self.data["kinds"],list(KINDS))
        self.assertEqual(len(self.data["panels"]),12)
        for k,h in source["code"].items():
            self.assertEqual(h,sha256((HERE/k).read_bytes()).hexdigest())

    def test_accounting(self):
        for p in self.data["panels"].values():
            self.assertEqual(len(p["waves"]),4)
            for kind in KINDS:
                for index,mode in enumerate(METHODS):
                    items = []
                    for wave in p["waves"]:
                        row = wave["frames"][kind]
                        self.assertEqual(len(row),8)
                        self.assertTrue(all(m[-1]==min(m[:-1],key=lambda x:x[0]) for m in row))
                        credits = [v[0] for v in wave["reference"]]
                        total,remainder = divmod(sum(credits),7)
                        self.assertEqual(remainder,0)
                        links = [total-v for v in credits]
                        lengths = [f[index][0] for f in row]
                        charges = []
                        for r,entry in enumerate(wave["bills"][kind][mode]):
                            peers = [j for j in range(8) if j!=r]
                            short = sum(lengths[j]>links[j] for j in peers)
                            fee = 1925+63*(kind=="prefix")+45*short+sum(lengths[j] for j in peers)
                            charges.append((credits[r],fee))
                            self.assertEqual(entry,[credits[r],fee,short])
                            if mode=="legacy":
                                self.assertEqual(fee,wave["reference"][r][2 if kind=="fresh" else 3]
                                                 +63*(kind=="prefix"))
                        items.append(charges)
                    self.assertEqual(p["status"][kind][mode],schedule(items))
        for kind in KINDS:
            primary = profile(self.data,kind,"best")
            self.assertLessEqual(primary["peak"],324)
            self.assertEqual(primary["losses"],0)
            self.assertEqual(expenses(self.data,kind,"best")["reference"],
                             [2887010,1432388,1429946,1463532])

    def test_timing(self):
        for path in ("timing.json","timing_repeat.json"):
            clock = json.loads((HERE/path).read_text())
            self.assertEqual(clock["stages"],list(STAGES))
            self.assertEqual(clock["clocks"],list(CLOCKS))
            self.assertEqual(clock["repeats"],REPEATS)
            self.assertEqual(set(clock["panels"]),set(self.data["panels"]))
            for kind in KINDS:
                for mode in METHODS:
                    values = trials(clock,kind,mode)
                    self.assertEqual(len(values),384)
                    self.assertTrue(all(len(t)==REPEATS and all(len(q)==8 and min(q)>=0 for q in t)
                                        for t in values))
