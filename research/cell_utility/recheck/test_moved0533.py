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
                ("hepta","h",5914,0,2027,1859,33362452,941,
                 "a7f45ba0a0d402a14ec78005581adeb64f71ae25b26af7a9c6fc02caeebc899f"),
                ("chain","c",434,0,11,8,46906,2,
                 "5d7f5fd89f59561dea039a42bf0ee74ad56c5729adee55c07f76748f4f88b8fa")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0455","0533")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"]==after["main"],tag=="c")
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0533","variants_0533"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0455"),read("variants_0533")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(after["main"],"fa24ba17912cf340026b16662e2a3682af198858")
                delta={k:x-a["overall"]["defined"][k] for k,x in b["overall"]["defined"].items()
                       if x!=a["overall"]["defined"][k]}
                self.assertEqual(delta,{})
                self.assertEqual(b["joint"]["heads"],478)
                self.assertEqual(b["same_packages"]["heads"],29)
                self.assertEqual(b["overall"]["blobs"],31282)
                self.assertEqual(b["overall"]["bytes"],564182097)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":1,"hepta-memory":1,"hepta-infer-core":1,"hepta-infer-worker-host":2})
            pairs=read("moved0533")[label]
            records=read("changes0533")[label]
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
