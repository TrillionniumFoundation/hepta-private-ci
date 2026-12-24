import json
import unittest

from .copying import HERE


class Ceiling(unittest.TestCase):
    def test_partitions(self):
        d = json.loads((HERE/"results.json").read_bytes())
        for part,n in (("dev",7666),("test",13239)):
            p = d[part]["cases"]
            self.assertEqual(p["all"]["calls"],n)
            for k,v in p["all"].items():
                self.assertEqual(p["first"][k]+p["later"][k],v)
                self.assertEqual(p["seen_keys"][k]+p["novel_key"][k],v)
            for b in p.values():
                for name in ("fields","complete"):
                    a = [b[m+"_"+name] for m in ("current","users","visible","prior","dictionary")]
                    self.assertEqual(a,sorted(a))
                for model,scope in (("carry","prior"),("backoff","dictionary")):
                    self.assertLessEqual(b[model+"_attempts"],b["fields"])
                    self.assertLessEqual(b[model+"_correct"],b[scope+"_fields"])
                    self.assertLessEqual(b[model+"_complete"],b[scope+"_complete"])
                    self.assertLessEqual(b[model+"_complete"],b[model+"_full_attempt"])
                    self.assertGreaterEqual(b[model+"_complete"],b["empty"])
