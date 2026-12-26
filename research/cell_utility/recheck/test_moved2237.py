from pathlib import Path
import json
import unittest
from .branches import describe, heads


class Saved(unittest.TestCase):
    def test_rebuild(self):
        def root(n):
            return Path(__file__).with_name(n)
        def read(n):
            return json.loads(root(n+".json").read_bytes())
        for label,tag,n,created,paths,regular,size,valid,sha in [
                ("hepta","h",5910,0,863,598,15265235,362,
                 "95a3a13c64a49598a37ea4a6ce115b074a14847c92ea8c4a458f2e86a24d672a"),
                ("chain","c",434,0,289,269,3805274,39,
                 "45c844e38b13c710711fac1689690e59d62bd767d65f8a734994d08bcba535bc")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("2153","2237")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"],after["main"])
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_2237","variants_2237"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_2153"),read("variants_2237")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(a["overall"]["defined"],b["overall"]["defined"])
                self.assertEqual(b["overall"]["mentioned"],dict(a["overall"]["mentioned"], admission=593))
                self.assertEqual(b["overall"]["blobs"],30199)
                self.assertEqual(b["overall"]["bytes"],544118493)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":21,"hepta-ndu":2})
            pairs=read("moved2237")[label]
            records=read("changes2237")[label]
            rebuilt=before.copy()
            self.assertEqual(sum(bool(x[2]) for x in pairs),1)
            self.assertEqual(len({x[1] for x in pairs}),len(pairs))
            for (x,y,skip),r in zip(pairs,records,strict=True):
                branch,=(b for b,v in after.items() if v==y)
                self.assertIn(x,before.values())
                if branch in before:
                    self.assertEqual(before[branch],x)
                rebuilt[branch]=y
                self.assertEqual(skip,branch.endswith("cell-utility-20261224-e814"))
                self.assertNotEqual(x,y)
                self.assertEqual((x,y,skip),(r["before"],r["after"],r.get("self_excluded",False)))
                self.assertFalse(r.get("bad_json"))
            self.assertEqual(after,rebuilt)
            self.assertEqual(sum(r["paths"] for r in records),paths)
            for key,value in (("read",regular),("bytes",size),("json",valid)):
                self.assertEqual(sum(r.get("counts",{}).get(key,0) for r in records),value)
