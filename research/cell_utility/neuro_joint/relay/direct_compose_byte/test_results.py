import json,unittest
from .run import HERE
from .table import factor
from .parent import ARMS


class TestResults(unittest.TestCase):
    def test_counts(self):
        raw = (HERE/"results.json").read_bytes()
        obj = factor(json.loads(raw),True)
        reference = json.loads((HERE.parent/"direct_compose_wave/results.json").read_bytes())
        for domain,x in obj["domains"].items():
            n,calls,frames = ((68,175,49) if domain=="airline" else (152,432,246))
            self.assertEqual(len(x["runs"]),36)
            for i,(sent,got) in enumerate(x["connections"]):
                self.assertEqual(sent,5+sum(q["pairs"][i][0]+3 for q in x["runs"]))
                self.assertEqual(got,2+sum(q["pairs"][i][1]+2 for q in x["runs"]))
            for mode,fmt in ARMS:
                baseline = reference["domains"][domain]["table"]["arms"][mode+"/32"]["static"]
                rows = [q for q in x["runs"] if (q["mode"],q["fmt"])==(mode,fmt)]
                self.assertEqual([q["rep"] for q in rows],list(range(-1,5)))
                for q in rows:
                    for k in ("ledger","commands","responses","steps"):
                        self.assertEqual(q[k],baseline[k])
                    self.assertLessEqual(q["escapes"],6)
                    extra = {"indexed":2*(calls+frames)+q["commands"],"count":q["commands"],"phase":q["escapes"]}
                    self.assertEqual(q["extra"],extra[fmt])
                    self.assertEqual(q["application"],sum(map(sum,q["pairs"])))
                    self.assertEqual(q["application"]-q["extra"],baseline["application"]-baseline["extra"])
                    self.assertEqual(q["groups_per_sec"],10**9*n//q["wall_ns"])
                    self.assertGreaterEqual(q["enclosed_ns"],q["wall_ns"])
                    self.assertTrue(all(x>=y for x,y in zip(q["ordered_ns"],q["ready_ns"],strict=True)))
                    self.assertEqual(q["ready_ns"][2],q["ordered_ns"][2])
                    self.assertEqual(len(q["workers_ns"]),3)
        self.assertEqual(json.loads(json.dumps(factor(obj))),json.loads(raw))
