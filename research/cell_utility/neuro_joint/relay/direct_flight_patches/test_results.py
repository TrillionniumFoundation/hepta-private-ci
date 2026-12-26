from fractions import Fraction as F
from unittest import TestCase
import json
from ..direct_flight.simulator import digest
from .run import HERE,SOURCE,ROLES,KEYS,lock
from .report import impact,entry,NAMES
from .wire import receive


class Recorded(TestCase):
    def test_scores(self):
        result,prior = [json.loads((d/"results.json").read_bytes()) for d in (HERE,SOURCE)]
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["prior"],digest(prior))
        for role in ROLES:
            for key in KEYS:
                for view in ("clock","sizes"):
                    for cut,cases in result[role][key][view].items():
                        if "unresolved" in cases:
                            continue
                        ref = prior[role][key][view][cut]["certificate"]
                        free = impact(cases["fit"],"regret-free-0","fit")["regret"]
                        self.assertGreaterEqual(free,F(ref["regret"]))
                        for part,rows in cases.items():
                            self.assertEqual(set(rows["ids"]),set(NAMES))
                            for record in rows["vectors"]:
                                for vals in zip(*record["values"],strict=True):
                                    gain,asks,fails,miss,lost,saved = map(F,vals)
                                    self.assertEqual(gain,saved-11*asks)
                                    self.assertLessEqual(fails,asks)
                                    self.assertGreaterEqual(lost,miss)
                                if part!="held" and record["payload"]:
                                    raw = bytes.fromhex(record["payload"][0][1])
                                    t,echo = receive(raw,view=="clock",1)
                                    self.assertTrue(t)
                                    self.assertEqual(len(raw)+len(echo),record["setup"][0])

    def test_optimality_cross_checks(self):
        result = json.loads((HERE/"results.json").read_bytes())
        for role in ROLES:
            for key in KEYS:
                for view in ("clock","sizes"):
                    for cut,cases in result[role][key][view].items():
                        if "unresolved" in cases:
                            continue
                        rows = cases["fit"]
                        all_stats = {n:impact(rows,n,"fit") for n in NAMES if n!="continue"}
                        for name in NAMES[2:]:
                            obj,t,w = name.split("-")
                            rate = {"free":0,"fresh":16}.get(t)
                            if rate is None:
                                rate = F(1,int(t))
                            def penalty(v):
                                b = v["transfer"][0]
                                return (v["regret"] if obj=="regret" else -v["margin"])+rate*(b+int(w)*bool(b))
                            self.assertEqual(penalty(all_stats[name]),min(map(penalty,all_stats.values())))
