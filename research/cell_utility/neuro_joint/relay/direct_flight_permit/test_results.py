from unittest import TestCase
import json
from ..direct_flight.simulator import digest
from .run import HERE,CASH,ROLES,KEYS,METHODS,lock
from .circuit import FIELDS


class Recorded(TestCase):
    def test_scenarios(self):
        data,prior = [json.loads((d/"results.json").read_bytes()) for d in (HERE,CASH)]
        self.assertEqual(data["previous"],digest(prior))
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["fields"],list(FIELDS))
        for role in ROLES:
            for key in KEYS:
                for view in ("clock","sizes"):
                    for rule in METHODS:
                        records = data[role][key][view][rule]
                        for part,row in records.items():
                            p = prior[role][key][view][rule]["implicit"][part]
                            expected = 48*p["count"]+sum(1+(x>0) for k in ("fixed","worst") for x in p[k])
                            paths,slots,a,d,f,b,r,w,s,g,m,l,closed = row["count"]
                            self.assertEqual(paths,expected)
                            self.assertLessEqual(a+d,slots)
                            self.assertLessEqual(f,a)
                            self.assertEqual(a,b)
                            self.assertEqual(r,2*a)
                            self.assertEqual(w,8*a)
                            self.assertEqual(g,s-r-b-w)
                            self.assertGreaterEqual(l,m)
                            self.assertLessEqual(m,slots-a)
                            self.assertLessEqual(closed,paths)
