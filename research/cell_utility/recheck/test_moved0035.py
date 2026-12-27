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
                ("hepta","h",5910,0,1107,840,17154569,375,
                 "600331b45fdbce24be7517e924c101696af0e1e91a29a29a1be1824a1815b61f"),
                ("chain","c",434,0,732,722,63003137,106,
                 "ba52aea7ff3b186cedf0a9e84032b88b552a7374b2d4a109c6481beb7ae82a9f")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("2355","0035")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"],after["main"])
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_0035","variants_0035"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                a,b=read("variants_2355"),read("variants_0035")
                self.assertEqual(a["observation_impl"],b["observation_impl"])
                self.assertEqual(a["overall"]["defined"],b["overall"]["defined"])
                self.assertEqual(b["overall"]["mentioned"],{
                    k:v+{'admission':4,'bundle':1,'revocation':1,'trajectory':1}.get(k,0)
                    for k,v in a['overall']['mentioned'].items()}
                )
                self.assertEqual(b["overall"]["blobs"],30336)
                self.assertEqual(b["overall"]["bytes"],546609438)
                change={k:x["blobs"]-a["packages"][k]["blobs"] for k,x in b["packages"].items()
                        if x!=a["packages"][k]}
                self.assertEqual(change,{"hepta-agentd":31,"hepta-memory":44,"hepta-neuron":0,
                                         "hepta-infer-core":7,"hepta-learning-artifacts":12,"hepta-learning-ledger":1})
            pairs=read("moved0035")[label]
            records=read("changes0035")[label]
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
                bad=["ba88f790bdc8c1ef05fb1b8e607e0f384b6f5901"] if y.startswith("f3c2e7134") else []
                self.assertEqual(r.get("bad_json",[]),bad)
            self.assertEqual(after,rebuilt)
            self.assertEqual(sum(r["paths"] for r in records),paths)
            for key,value in (("read",regular),("bytes",size),("json",valid)):
                self.assertEqual(sum(r.get("counts",{}).get(key,0) for r in records),value)
