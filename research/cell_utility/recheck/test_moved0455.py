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
                ("hepta","h",5914,1,9636,9419,160041438,4469,
                 "0a4e97afa904540133510ee0f9ff918dfb53481d1dc73c2d310b5c0772135177"),
                ("chain","c",434,0,50,47,287092,19,
                 "c291041118c9122f0e3c000eb16283b6b0fb2908ac9db13d3e55b931b1a536e5")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0434","0455")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"]==after["main"],tag=="c")
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0455","variants_0455"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0434"),read("variants_0455")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(after["main"],"9dff540f8837b3dfe08f7def9da1c8a3614a04a1")
                delta={k:x-a["overall"]["defined"][k] for k,x in b["overall"]["defined"].items()
                       if x!=a["overall"]["defined"][k]}
                self.assertEqual(delta,{})
                self.assertEqual(b["joint"]["heads"],478)
                self.assertEqual(b["same_packages"]["heads"],29)
                self.assertEqual(b["overall"]["blobs"],31277)
                self.assertEqual(b["overall"]["bytes"],564058896)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":1,"hepta-memory":0})
            pairs=read("moved0455")[label]
            records=read("changes0455")[label]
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
                extra = branch=="integration/hia-prompt-terminal"
                if extra:
                    self.assertEqual(x,before["rewrite/hia-gnu-qualification-758fa3df"])
                self.assertEqual(r.get("bad_json",[]),
                                 ["fcbd86a7a4ab162ccc754aec1e93e45111993062"] if extra else [])
            self.assertEqual(after,rebuilt)
            self.assertEqual(sum(r["paths"] for r in records),paths)
            for key,value in (("read",regular),("bytes",size),("json",valid)):
                self.assertEqual(sum(r.get("counts",{}).get(key,0) for r in records),value)
