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
                ("hepta","h",5914,0,1750,1517,31490781,932,
                 "123fdf102ee71c0563058ff5f2677a637c6f0e90380b76b6cb6643912e27ddb0"),
                ("chain","c",434,0,12,6,28137,2,
                 "e5670da3707fe0287dd66240aa31a66ecfb03389e7f7235bb2740dfa8b8689b9")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0710","0805")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"]==after["main"], tag=="c")
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0805","variants_0805"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0710"),read("variants_0805")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(before["main"],"d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa")
                self.assertEqual(after["main"],"48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf")
                delta={k:x-a["overall"]["defined"][k] for k,x in b["overall"]["defined"].items()
                       if x!=a["overall"]["defined"][k]}
                self.assertEqual(delta,{})
                self.assertEqual(b["joint"]["heads"],478)
                self.assertEqual(b["same_packages"]["heads"],29)
                self.assertEqual(b["overall"]["blobs"],31383)
                self.assertEqual(b["overall"]["bytes"],566285469)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":3})
            pairs=read("moved0805")[label]
            records=read("changes0805")[label]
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
