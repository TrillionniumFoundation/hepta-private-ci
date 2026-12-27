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
                ("hepta","h",5913,0,1783,1491,32791577,450,
                 "73ce0e9edda76e2bd48fc48b66f614923f2d1a0fbbe4e4ef01b9022aedb44302"),
                ("chain","c",434,0,327,324,3866567,94,
                 "b2b8d18199d03a0b0b885566cf17e09b6f20293d174462f9282e341d55bab52a")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0234","0315")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"]==after["main"],tag=="c")
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0315","variants_0315"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0234"),read("variants_0315")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(after["main"],"0767cb0774c4ef2829f6b432d2f503ae95d9851e")
                delta={k:x-a["overall"]["defined"][k] for k,x in b["overall"]["defined"].items()
                       if x!=a["overall"]["defined"][k]}
                self.assertEqual(delta,{})
                self.assertEqual(b["joint"]["heads"],477)
                self.assertEqual(b["same_packages"]["heads"],29)
                self.assertEqual(b["overall"]["blobs"],31252)
                self.assertEqual(b["overall"]["bytes"],563549337)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual((len(change),change["hepta-agentd"],change["hepta-intuition"]),(6,7,9))
            pairs=read("moved0315")[label]
            records=read("changes0315")[label]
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
