import json,unittest
from .run import HERE
from .table import factor
from .wire import MODES


class TestResults(unittest.TestCase):
    def test_evidence(self):
        raw = (HERE/"results.json").read_bytes()
        obj = factor(json.loads(raw),True)
        reference = json.loads((HERE.parent/"direct_compose_schema/results.json").read_bytes())
        for domain,x in obj["domains"].items():
            expected = reference["domains"][domain]
            groups,calls,writes,frames = ((68,175,180,49) if domain=="airline" else (152,432,586,246))
            self.assertEqual(len(x["variants"]),4)
            for name,entry in x["variants"].items():
                cached = name.endswith("/cache")
                self.assertEqual(sum(v["cached"] for v in entry["opening"]),3*groups*int(cached))
                self.assertEqual([v["bootstrap"] for v in entry["opening"]],entry["bootstrap"])
                for i,(sent,got) in enumerate(entry["connections"]):
                    self.assertEqual(sent,5+sum(q["pairs"][i][0]+3 for q in entry["runs"]))
                    self.assertEqual(got,2+sum(q["pairs"][i][1]+2 for q in entry["runs"]))
                self.assertEqual(len(entry["runs"]),30)
                for mode in MODES:
                    rows = [q for q in entry["runs"] if q["mode"]==mode]
                    self.assertEqual([q["rep"] for q in rows],list(range(-1,5)))
                    for q in rows:
                        self.assertEqual([q[k] for k in ("groups","calls","writes","frames")],
                                         [groups,calls,writes,frames])
                        self.assertEqual(q["application"],sum(map(sum,q["pairs"])))
                        self.assertEqual(q["application"],expected["fixed"]+expected["modes"][mode]["frames"]["payload"])
                        self.assertEqual(q["groups_per_sec"],10**9*groups//q["wall_ns"])
                        self.assertEqual(q["barrier"],15)
                        self.assertGreaterEqual(q["enclosed_ns"],q["wall_ns"])
                        self.assertGreaterEqual(q["p95_ns"],q["median_ns"])
                        self.assertGreaterEqual(q["peak_ns"],q["p95_ns"])
                        self.assertEqual(len(q["workers_ns"]),3)
        self.assertEqual(json.loads(json.dumps(factor(obj))),json.loads(raw))
