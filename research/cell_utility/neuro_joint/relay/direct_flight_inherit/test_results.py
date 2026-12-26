from fractions import Fraction as F
import json
from unittest import TestCase
from .run import HERE,BASIS,lock,digest
from .history import METHODS


class Replay(TestCase):
    def test_latch(self):
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["previous"],digest(json.loads((BASIS/"results.json").read_bytes())))
        for key,rec in data["tables"].items():
            self.assertEqual(key,digest(rec))
            rows = rec["strategies"]
            self.assertEqual(rows["edit"],rows["bp"])
            self.assertEqual(rows["reset"],rows["reset_bp"])
            k,s = rec["eligible"],rec["second_gross"]
            expected = 2*(1-F(3,4)**k)
            latch = rows["latch"]
            self.assertEqual(F(latch["iid"]["stats"][0]),expected)
            self.assertEqual(F(latch["iid"]["net"][2]),expected*(F(s,2*k)-11) if k else 0)
            self.assertEqual(F(latch["persistent"]["net"][2]),F(s-11*k,2))
            self.assertEqual(F(rows["always"]["iid"]["net"][2]),F(s-22*k,4))
            for method in METHODS:
                current = rows[method]
                self.assertEqual(current["persistent"]["net"],current["common"]["net"])
                self.assertEqual(current["persistent"]["stats"][0],current["common"]["stats"][0])
                a,b,c,control,written,labels = current["transfer"]
                self.assertEqual(b,(a-1).bit_length())
                self.assertEqual(c,(b+7)//8)
                self.assertEqual(labels,2*a)
                for law in ("iid","persistent","mixed"):
                    obs,rev,avg,lo,hi = map(F,current[law]["net"])
                    self.assertTrue(all(lo<=z<=hi for z in (obs,rev,avg)))

    def test_more_copies(self):
        d = json.loads((HERE/"results.json").read_bytes())
        for role in ("original","exchanged"):
            for key in ("matched","local","gate"):
                for name in ("fresh","old"):
                    group = d[role][key][name]
                    first = d["tables"][group["1"]]
                    k = first["eligible"]
                    for n,token in group.items():
                        row = d["tables"][token]
                        self.assertEqual(row["eligible"],k*int(n))
                        rec = row["strategies"]["latch"]["replayed"]
                        self.assertEqual(F(rec["iid"][2]),2*(1-F(3,4)**k))
                        self.assertEqual(F(rec["persistent"][2]),F(k,2))
                        self.assertLessEqual(F(row["mixed_information_bound"]),F(row["mixed_known_law"]))
