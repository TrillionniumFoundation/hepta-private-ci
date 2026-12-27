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
                ("hepta","h",5915,1,1831,1632,47670896,820,
                 "393c89df0b55dca8ff0b6a14a013360d81d8017a782a5a5ceb1c304edda0b0ca"),
                ("chain","c",434,0,6,0,0,0,
                 "7cc6559572f53a82bfc4aeacc7c730ad64ef88ae152e5aadf3fb1d6460dac58c")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0805","0900")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"]==after["main"], tag=="c")
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0900","variants_0900"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0805"),read("variants_0900")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(before["main"],"48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf")
                self.assertEqual(after["main"],"19ba9b3d5f821446ffc70206491add40b6951afe")
                delta={k:x-a["overall"]["defined"][k] for k,x in b["overall"]["defined"].items()
                       if x!=a["overall"]["defined"][k]}
                self.assertEqual(delta,{})
                self.assertEqual(b["joint"]["heads"],479)
                self.assertEqual(b["same_packages"]["heads"],29)
                self.assertEqual(b["overall"]["blobs"],31416)
                self.assertEqual(b["overall"]["bytes"],566903056)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"app-server":0,"hepta-agentd":8,"hepta-automation":5,
                    "hepta-bellman-operator":5,"hepta-learning-artifacts":1,
                    "hepta-learning-ledger":12,"hepta-memory":1,"hepta-ndu":1})
            pairs=read("moved0900")[label]
            records=read("changes0900")[label]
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
