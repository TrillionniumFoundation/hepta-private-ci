from unittest import TestCase
import json
from .run import HERE,lock
from .transport import TOPOLOGY,INTERVALS


class Test(TestCase):
    def test_records(self):
        data = json.loads((HERE/"results.json").read_bytes())
        old = json.loads((HERE.parent/"direct_cancel_memory/results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["choice"],json.loads((HERE/"selection.json").read_bytes())["choice"])
        for tag,x in data["choice"]["bills"].items():
            n = x["calls"]
            self.assertEqual(n["fresh"],n["repeated"]+n["unique"])
            self.assertLessEqual(n["new_unique"],n["unique"])
            for (top,fees) in x["fees"].items():
                t,s = top.split("/")
                self.assertEqual(fees["rounds"],n["turns"]//int(s))
                self.assertEqual(fees["sync"],fees["rounds"]*(368 if t=="ring" else 644))
                self.assertEqual(sum(fees["load"]),2*fees["sync"])
        for tag,r in data["evaluation"]["panels"].items():
            previous = old["evaluation"]["panels"][tag]
            self.assertEqual(r["calls"],previous["fresh"])
            self.assertEqual(r["tasks"],previous["tasks"])
            for t in TOPOLOGY:
                m = r["metrics"]
                a = m[t+"/0/local"]
                b = previous["metrics"][t+"/1/live"]
                for field in ("loss","macro","hits","false"):
                    self.assertEqual(a[field],b[field])
                self.assertEqual(a["static"],b["gain"])
                for s in INTERVALS:
                    v,d = (m[t+"/"+str(s)+"/"+k] for k in ("volume","status"))
                    self.assertEqual(v["added"],d["added"])
                    self.assertLessEqual(abs(d["gain"]-v["gain"]-d["content"]),1)
