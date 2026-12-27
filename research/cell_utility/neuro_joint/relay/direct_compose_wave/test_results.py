import json,unittest
from .run import HERE
from .table import factor
from .parent import ARMS


class TestResults(unittest.TestCase):
    def test_counts(self):
        raw = (HERE/"results.json").read_bytes()
        obj = factor(json.loads(raw),True)
        reference = json.loads((HERE.parent/"direct_compose_schema/results.json").read_bytes())
        for domain,x in obj["domains"].items():
            expected = reference["domains"][domain]
            n,calls,writes,frames = ((68,175,180,49) if domain=="airline" else (152,432,586,246))
            self.assertEqual(len(x["runs"]),48)
            for i,(sent,got) in enumerate(x["connections"]):
                self.assertEqual(sent,5+sum(q["pairs"][i][0]+3 for q in x["runs"]))
                self.assertEqual(got,2+sum(q["pairs"][i][1]+2 for q in x["runs"]))
            common = x["runs"][0]["ledger"]
            self.assertEqual([common[k] for k in ("activation_1","dispatch","writes","state_queries")],
                             [n,calls,writes,frames])
            self.assertEqual(sum(common[f"activation_{j}"] for j in range(1,4)),calls)
            self.assertEqual(sum(common[f"response_{j}"] for j in range(1,4)),common["metadata"]+common["length_bytes"])
            for mode,width in ARMS:
                rows = [q for q in x["runs"] if (q["mode"],q["width"])==(mode,width)]
                self.assertEqual([q["rep"] for q in rows],list(range(-1,5)))
                for q in rows:
                    self.assertEqual(q["ledger"],common)
                    self.assertEqual(q["extra"],2*(calls+frames)+q["commands"] if width else 0)
                    self.assertEqual(q["application"],sum(map(sum,q["pairs"])))
                    self.assertEqual(q["application"]-q["extra"],
                                     expected["fixed"]+expected["modes"][mode]["frames"]["payload"])
                    self.assertEqual(q["groups_per_sec"],10**9*n//q["wall_ns"])
                    self.assertGreaterEqual(q["enclosed_ns"],q["wall_ns"])
                    if width:
                        self.assertLessEqual(q["steps"],7*((n+width-1)//width))
                    else:
                        self.assertEqual((q["commands"],q["responses"],q["steps"]),
                                         (2*(calls+frames),calls+frames,calls+frames))
                    if width in (0,1):
                        self.assertEqual(q["delayed"],0)
                    for k in ("ready_ns","ordered_ns","window_ns","window_ordered_ns","order_wait_ns"):
                        self.assertEqual(sorted(q[k]),q[k])
                    self.assertTrue(all(x>=y for x,y in zip(q["ordered_ns"],q["ready_ns"],strict=True)))
                    self.assertEqual(q["ready_ns"][2],q["ordered_ns"][2])
                    self.assertEqual(len(q["workers_ns"]),3)
        self.assertEqual(json.loads(json.dumps(factor(obj))),json.loads(raw))
