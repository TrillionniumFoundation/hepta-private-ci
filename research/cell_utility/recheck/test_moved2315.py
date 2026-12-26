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
                ("hepta","h",5910,0,981,681,20466995,390,
                 "c6d861907363ae87cac150a466ed038a13c22f2858a4fdf6ddaf18ea02b09ccc"),
                ("chain","c",434,0,336,327,5073247,49,
                 "49f359c1433d03d84616f1f1ef250cf0359f18489c1a634a4b5cc599704eabcf")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("2237","2315")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"],after["main"])
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_2315","variants_2315"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_2237"),read("variants_2315")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(a["overall"]["defined"],b["overall"]["defined"])
                self.assertEqual(b["overall"]["mentioned"],dict(a["overall"]["mentioned"], admission=593))
                self.assertEqual(b["overall"]["blobs"],30199)
                self.assertEqual(b["overall"]["bytes"],544122121)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":0})
            pairs=read("moved2315")[label]
            records=read("changes2315")[label]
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
                bad=["d1561f20af29d3d9f89b9183f538ce0287cfca33"] if y.startswith("e3c4ad295") else []
                self.assertEqual(r.get("bad_json",[]),bad)
            self.assertEqual(after,rebuilt)
            self.assertEqual(sum(r["paths"] for r in records),paths)
            for key,value in (("read",regular),("bytes",size),("json",valid)):
                self.assertEqual(sum(r.get("counts",{}).get(key,0) for r in records),value)
