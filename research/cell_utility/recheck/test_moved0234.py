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
                ("hepta","h",5913,3,35996,35599,2318117890,12340,
                 "f3849058fe337502a8c68e4c7a97cf7e6f4d8c42272c35d22d15de3ad7bf3617"),
                ("chain","c",434,0,233,225,3507555,36,
                 "e0b7a6059615225944a6af681d23d62de2905a92d13532b8812b940751c9671f")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("0152","0234")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"]==after["main"],tag=="c")
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0234","variants_0234"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_0152"),read("variants_0234")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(after["main"],"8308c4311be34fd59997d52ecc6ed3e7db662fb5")
                near=read("nearest0234")
                self.assertEqual(near["before"],describe(before))
                self.assertEqual(near["after"],describe(after))
                self.assertEqual(near["novel"],2348)
                self.assertEqual(near["regular"],60031)
                self.assertEqual(near["ties"],1)
                delta={k:x-a["overall"]["defined"][k] for k,x in b["overall"]["defined"].items()
                       if x!=a["overall"]["defined"][k]}
                self.assertEqual(delta,dict(admission=1,bundle=1,revocation=2,rollback=1))
                self.assertEqual(b["joint"]["heads"],477)
                self.assertEqual(b["same_packages"]["heads"],29)
                self.assertEqual(b["overall"]["blobs"],31224)
                self.assertEqual(b["overall"]["bytes"],562979567)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual((len(change),change["hepta-agentd"],change["hepta-neuron"]),(14,432,68))
            pairs=read("moved0234")[label]
            records=read("changes0234")[label]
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
                if tag=="h" and y==near["tip"]:
                    self.assertEqual(after[near["branch"]],y)
                    self.assertEqual([r["paths"],x],[near["nearest"][0][0],near["nearest"][0][2]])
                    self.assertEqual(r["bad_json"],["e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"]*10)
                else:
                    self.assertEqual(r.get("bad_json",[]),[])
            self.assertEqual(after,rebuilt)
            self.assertEqual(sum(r["paths"] for r in records),paths)
            for key,value in (("read",regular),("bytes",size),("json",valid)):
                self.assertEqual(sum(r.get("counts",{}).get(key,0) for r in records),value)
