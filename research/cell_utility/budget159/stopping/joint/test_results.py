from pathlib import Path
from unittest import TestCase
import json


class Checks(TestCase):
    def test_receipts(self):
        p = Path(__file__).parent
        r = json.loads((p/"results.json").read_bytes())
        train = json.loads((p.parent/"training.json").read_bytes())
        self.assertEqual(r["new_worlds"]+r["adoptions"]+r["actual_upstream_inputs"],0)
        self.assertEqual(r["hand"]["returns"],4)
        self.assertEqual(r["hand"]["expected_refusals"],8)
        self.assertEqual(set(r["laws"]),{"learned","independent"})
        self.assertEqual(len(r["archives"]),4)
        traces = {}
        for name,data in r["laws"].items():
            outputs = data["per_word"]
            self.assertEqual(set(outputs),set(r["archives"]))
            self.assertEqual(sum(v["counts"]["atoms"] for v in outputs.values()),2656)
            self.assertEqual(sum(v["counts"]["predictions"] for v in outputs.values()),4221)
            for k,report in outputs.items():
                self.assertEqual(report["counts"]["worlds"],256)
                self.assertEqual(traces.setdefault(k,report["trace"]),report["trace"])
                for bill,n in zip(report["reader"],data["frames"],strict=True):
                    self.assertEqual(bill["retained_world_event_endpoints_validated"]+
                                     bill["retained_world_event_terms_validated"],n)
                if k in train["archive"]:
                    old = train["archive"][k]
                    self.assertEqual(report["trace"],old["trace"])
                    self.assertEqual(r["archives"][k],old["archive"])
                    if name=="learned":
                        self.assertEqual(report["metrics"],old["raw"])
            def lower(x,y):
                def score(k):
                    return outputs[str(r["controls"][k])]["metrics"]["J"]
                return score(x)[1]<score(y)[0]
            self.assertTrue(lower("parent","primary"))
            self.assertEqual(lower("primary","free"),name=="learned")
            self.assertEqual(lower("free","parent"),name=="independent")
