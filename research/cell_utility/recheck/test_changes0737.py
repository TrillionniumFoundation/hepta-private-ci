import json
from pathlib import Path
from unittest import TestCase
from .changes0737 import prune

HERE = Path(__file__).parent


class SeparateClaims(TestCase):
    def test_census(self):
        a = json.loads((HERE/"changes0737.json").read_bytes())
        groups = a["changes"]
        self.assertEqual(len(groups),9)
        for key,n in (("paths",1045),("read",626),("bytes",19354870),("json",332),("rust",44)):
            self.assertEqual(sum(v.get(key,0) for v in groups.values()),n)
        self.assertEqual((a["shared"]["cases"],a["shared"]["summaries"]),(80503500,12))
        self.assertEqual((a["dispatch"]["requests"],sum(a["dispatch"]["models"].values())),(16284,16284))
        self.assertEqual(a["prior_failures"],2)
        self.assertEqual(len(a["speech"]["matched"]),3)
        self.assertFalse(a["speech"]["same_metric_proved"])
        self.assertFalse(a["adoptions"] or a["new_independent_runs"])

    def test_mismatch(self):
        sample = dict(rows=[[0,1,5]],cases=5,tables=1,digest="a")
        newer = dict(sample,device="Example")
        self.assertEqual(prune(sample,newer)["cases"],5)
        self.assertRaises(ValueError,prune,sample,dict(newer,digest="b"))

    def test_readouts(self):
        data = json.loads((HERE/"changes0737.json").read_bytes())["transport"]
        self.assertEqual(data["summary"]["actions"],97850)
        self.assertEqual(data["summary"]["action_differences"],0)
        for v in data["panels"].values():
            self.assertEqual(v["net"],10*v["correct"]-v["calls"])
            self.assertEqual(v["native_invocations"],2*v["calls"]+v["cases"])
