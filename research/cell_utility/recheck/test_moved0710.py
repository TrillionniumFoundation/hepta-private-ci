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
                ("hepta","h",5914,0,2435,2264,50805342,915,
                 "3375df58518f18708567c199315afb20c0b60fa32d9a7b74690a72b237239e98"),
                ("chain","c",434,0,29,22,98352,5,
                 "ba5b1b17befd2a33ba1f0df27a45f7f60a09477ce60cdf017227dbe569f7b901")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0615","0710")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"]==after["main"], tag=="c")
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0710","variants_0710"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0615"),read("variants_0710")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(before["main"],"fa24ba17912cf340026b16662e2a3682af198858")
                self.assertEqual(after["main"],"d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa")
                delta={k:x-a["overall"]["defined"][k] for k,x in b["overall"]["defined"].items()
                       if x!=a["overall"]["defined"][k]}
                self.assertEqual(delta,dict(bundle=1,rollback=1))
                self.assertEqual(b["joint"]["heads"],478)
                self.assertEqual(b["same_packages"]["heads"],29)
                self.assertEqual(b["overall"]["blobs"],31380)
                self.assertEqual(b["overall"]["bytes"],566235091)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":18,"hepta-infer-worker-host":27,
                                         "hepta-learning-artifacts":45,"hepta-memory":7,"hepta-runtime":0})
            pairs=read("moved0710")[label]
            records=read("changes0710")[label]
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
