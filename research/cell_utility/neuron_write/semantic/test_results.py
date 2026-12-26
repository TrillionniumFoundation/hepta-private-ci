from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase


HERE = Path(__file__).parent


def load(name):
    return json.loads((HERE/(name+".json")).read_bytes())


class SemanticAudit(TestCase):
    def test_identity(self):
        r,s = load("results"),load("sealed")
        for k,v in s["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(r["seal"],sha256((HERE/"sealed.json").read_bytes()).hexdigest())
        self.assertEqual(r["seed"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(len(set(r["prefixes"])),24)
        for prev in ("interval","contrast","window"):
            self.assertFalse(set(r["prefixes"])&set(load("../"+prev+"/results")["prefixes"]))
        old = load("../window/sealed")["methods"]
        for k,v in s["methods"].items():
            self.assertTrue(v["accepted"])
            self.assertEqual(v["weights"],old["adam" if k=="adam" else "prototype"]["weights"])
        self.assertTrue(r["restored"])
        self.assertEqual(r["adoptions"],0)
        self.assertLess(max(max(v.values()) for v in r["cache_errors"].values()),.005)

    def test_gate_and_column(self):
        r = load("results")
        self.assertFalse(any(r["passes"].values()))
        self.assertFalse(r["faster"])
        for k,v in r["raw"].items():
            self.assertEqual(sum(row["count"] for row in v.values()),1464)
            self.assertEqual(v["conflict"]["kept"],sum(v["conflict"]["by_instruction"]))
            for group in ("transfer","paraphrase"):
                u = v[group]
                self.assertEqual(u["hits"],sum(u["by_context"]))
                self.assertEqual(u["hits"],sum(u["by_task"]))
                self.assertEqual(u["by_task"],list(map(sum,zip(*u["by_wording"],strict=True))))
            if k not in ("bare","unguarded"):
                self.assertEqual(v["conflict"]["active"],0)
                self.assertEqual(v["conflict"]["kept"],360)
        a,b,c = [r["raw"][m] for m in ("semantic","adam","unguarded")]
        for k in a:
            self.assertEqual(a[k]["active"],b[k]["active"])
            if k!="conflict":
                self.assertEqual(a[k],c[k])
        self.assertEqual(a["paraphrase"]["correct_gate"],264)
        self.assertEqual(b["paraphrase"]["hits"],264)
        self.assertEqual(a["paraphrase"]["hits"],221)
        self.assertEqual(a["near"]["kept"],156)
        self.assertEqual(c["conflict"]["kept"],24)
        self.assertEqual(a["wiki"]["kl"],0)
        self.assertEqual([k for k,v in r["criteria"]["semantic"].items() if not v],["near"])

    def test_full_cost(self):
        for t in (load("times"),load("timing")["repeat_train"]):
            self.assertEqual(len(t["rounds"]),4)
            for k,v in t["median"].items():
                for p in v:
                    for u in v[p]:
                        self.assertEqual(v[p][u],sorted(a[k][p][u] for a in t["rounds"][1:])[1])
        for v in load("timing")["inference"].values():
            self.assertGreaterEqual(v["total_cpu_ms"],sum(v[k+"_cpu_ms"] for k in ("tokens","route","forward")))
