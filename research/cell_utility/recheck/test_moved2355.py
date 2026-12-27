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
                ("hepta","h",5910,0,1165,904,26301541,476,
                 "55a42a6d370616263c9a5e60c479ab52c172d7f063ec84488e7665704c599f40"),
                ("chain","c",434,0,876,859,70843300,132,
                 "43069f99fcdb587d048295f963f24ef663be7e7f3e54921e26249dc40d12c386")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("2315","2355")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"],after["main"])
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_2355","variants_2355"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_2315"),read("variants_2355")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(a["overall"]["defined"],b["overall"]["defined"])
                self.assertEqual(b["overall"]["mentioned"],{
                    k:v+int(k in {'admission','contract','edit','head','statistics','trajectory'})
                    for k,v in a['overall']['mentioned'].items()}
                )
                self.assertEqual(b["overall"]["blobs"],30241)
                self.assertEqual(b["overall"]["bytes"],544812841)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":24,"hepta-memory":13,"hepta-neuron":5})
            pairs=read("moved2355")[label]
            records=read("changes2355")[label]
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
                bad=["7692d8a4994dd19161bdae0270af63de6108ecdd"] if y.startswith("8b11fd54c") else []
                self.assertEqual(r.get("bad_json",[]),bad)
            self.assertEqual(after,rebuilt)
            self.assertEqual(sum(r["paths"] for r in records),paths)
            for key,value in (("read",regular),("bytes",size),("json",valid)):
                self.assertEqual(sum(r.get("counts",{}).get(key,0) for r in records),value)
