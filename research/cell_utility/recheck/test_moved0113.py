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
                ("hepta","h",5910,0,3277,2972,54128643,1439,
                 "0cff34cf99c2f89540fb1c6292cba8e3fc2bc1faef3065afc32652c3da679237"),
                ("chain","c",434,0,223,213,2561293,46,
                 "e9851bb8047a354a61d43d9ec70b4524033eb7ce2587fe90061643800e16b023")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0035","0113")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"],after["main"])
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0113","variants_0113"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0035"),read("variants_0113")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(a["overall"]["defined"],b["overall"]["defined"])
                self.assertEqual(b["overall"]["mentioned"],{
                    k:v+{'admission':1}.get(k,0)
                    for k,v in a['overall']['mentioned'].items()}
                )
                self.assertEqual(b["overall"]["blobs"],30345)
                self.assertEqual(b["overall"]["bytes"],546738209)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-memory":2,"hepta-neuron":2,
                                         "hepta-learning-artifacts":3,"hepta-learning-ledger":2})
            pairs=read("moved0113")[label]
            records=read("changes0113")[label]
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
