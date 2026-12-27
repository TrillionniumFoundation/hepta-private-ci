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
                ("hepta","h",5910,0,1091,786,12905292,402,
                 "4b262d7ff10e032cb359420249f47207c64a8d1e4b2fb9112506185c17652979"),
                ("chain","c",434,0,141,138,1958882,23,
                 "a9a4bf3b1345d23071536f68b27db2b0637f53013aa4f21f41935f20a5cd94ca")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0113","0152")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"],after["main"])
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0152","variants_0152"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0113"),read("variants_0152")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(a["overall"]["defined"],b["overall"]["defined"])
                self.assertEqual(b["overall"]["mentioned"],a["overall"]["mentioned"])
                self.assertEqual(b["overall"]["blobs"],30345)
                self.assertEqual(b["overall"]["bytes"],546740685)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":0})
            pairs=read("moved0152")[label]
            records=read("changes0152")[label]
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
                self.assertEqual(r.get("bad_json",[]),[])
            self.assertEqual(after,rebuilt)
            self.assertEqual(sum(r["paths"] for r in records),paths)
            for key,value in (("read",regular),("bytes",size),("json",valid)):
                self.assertEqual(sum(r.get("counts",{}).get(key,0) for r in records),value)
