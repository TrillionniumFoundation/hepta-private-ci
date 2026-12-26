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
                ("hepta","h",5910,3,1052,810,18058346,536,
                 "b70123c5be805ca3c93e063d8eafac93bf03819539656eee79ce7ab5578d7272"),
                ("chain","c",434,0,235,214,2843408,35,
                 "958444edbaacf7e531b832829215a75c75d7e451c7ef6b5c9720c40654147329")]:
            before,after=[heads(root(tag+i+".tsv").read_text()) for i in ("2112","2153")]
            self.assertEqual(describe(after),dict(count=n,sha256=sha))
            self.assertEqual(before["main"],after["main"])
            self.assertEqual(len(after.keys()-before.keys()),created)
            self.assertFalse(before.keys()-after.keys())
            if tag=="h":
                for key in ("hepta_trees_2153","variants_2153"):
                    self.assertEqual(describe(after),read(key)["snapshot"])
                for key in ("overall","observation_impl"):
                    self.assertEqual(read("variants_2112")[key],read("variants_2153")[key])
            pairs=read("moved2153")[label]
            records=read("changes2153")[label]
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
                self.assertFalse(r.get("bad_json"))
            self.assertEqual(after,rebuilt)
            self.assertEqual(sum(r["paths"] for r in records),paths)
            for key,value in (("read",regular),("bytes",size),("json",valid)):
                self.assertEqual(sum(r.get("counts",{}).get(key,0) for r in records),value)
