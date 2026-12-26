from pathlib import Path
import json
import unittest
from .branches import describe, heads


class TestSavedSnapshot(unittest.TestCase):
    def test_pair(self):
        def root(name):
            return Path(__file__).with_name(name)
        def read(name):
            return json.loads(root(name+".json").read_bytes())
        pins=read("moved2112")
        totals=read("changes2112")
        meta=read("inventory1954")
        for name,tag,n,paths,regular,size,good in [
                ("hepta","h",5907,2112,1753,27319286,773),("chain","c",434,271,243,3450199,37)]:
            now=heads(root(tag+"2112.tsv").read_text())
            older=now.copy()
            self.assertEqual(len(now),n)
            self.assertEqual(now["main"],meta[name]["main"])
            self.assertEqual(len({r[1] for r in pins[name]}),len(pins[name]))
            self.assertEqual(sum(int(r[2]) for r in pins[name]),1)
            for (x,y,skip),r in zip(pins[name],totals[name],strict=True):
                branch,=(b for b,t in now.items() if t==y)
                self.assertNotEqual(x,y)
                older[branch]=x
                self.assertEqual((x,y,skip),(r["before"],r["after"],r.get("self_excluded",False)))
                self.assertFalse(r.get("bad_json"))
            if name=="hepta":
                self.assertEqual(describe(older)["sha256"],meta[name]["snapshot"])
                for key in ("hepta_trees_2112","variants_2112"):
                    self.assertEqual(describe(now),read(key)["snapshot"])
            else:
                self.assertEqual(describe(now)["sha256"],
                                 "6ba9b2a8afe60935bd784834be34356ba5b832eb893665576a87299cbde86965")
                self.assertEqual(describe(older)["sha256"],
                                 "86c2ae3c031f088425197c7788e4a8f6565a6231e52a90a84ff1d886513d8af9")
            self.assertEqual(sum(r["paths"] for r in totals[name]),paths)
            for key,value in (("read",regular),("bytes",size),("json",good)):
                self.assertEqual(sum(r.get("counts",{}).get(key,0) for r in totals[name]),value)
