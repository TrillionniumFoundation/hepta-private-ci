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
                ("hepta","h",5913,0,1251,970,77381158,513,
                 "0783c7f2d1a55e649fa306ab3d722dbfe9262c221ff42a250880d581f0808051"),
                ("chain","c",434,0,322,319,6813202,86,
                 "75ee9536896b9ae601036a473985542849c350584766e7b7eba99499cfcfb83f")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0315","0355")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"],after["main"])
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0355","variants_0355"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0315"),read("variants_0355")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(after["main"],"0767cb0774c4ef2829f6b432d2f503ae95d9851e")
                delta={k:x-a["overall"]["defined"][k] for k,x in b["overall"]["defined"].items()
                       if x!=a["overall"]["defined"][k]}
                self.assertEqual(delta,{})
                self.assertEqual(b["joint"]["heads"],477)
                self.assertEqual(b["same_packages"]["heads"],29)
                self.assertEqual(b["overall"]["blobs"],31274)
                self.assertEqual(b["overall"]["bytes"],563995284)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":15,"hepta-learning-ledger":6,"hepta-memory":1})
            pairs=read("moved0355")[label]
            records=read("changes0355")[label]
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
