"""Regression checks on recorded metadata only. No cargo, git, model or host execution."""
import argparse
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import preflight as p
import verify as v

archive = (v.HERE / "proof.zb64").read_bytes()
index_file = None


class Scope(unittest.TestCase):
    def setUp(self):
        self.e = v.load(archive)

    def test_existing(self):
        self.assertEqual(p.sha(archive),v.WITNESS)
        self.assertEqual(v.verify(self.e), json.loads((v.HERE/"scope.json").read_bytes()))

    def test_different_branch(self):
        self.e["published"]["185"]["ancestor"]=p.REF["c1"][1]
        self.assertRaisesRegex(ValueError,"published identity",v.reconstruct,self.e)

    def test_changed_root(self):
        self.e["roots"]["192"]["codex-rs"][1]=p.REF["883"][1]
        self.assertRaisesRegex(ValueError,"main root",v.reconstruct,self.e)

    def test_prior_114(self):
        self.e["helper_trees"]["docs/modules"].popitem()
        self.assertRaisesRegex(ValueError,"prerequisite",v.reconstruct,self.e)

    def test_export_move(self):
        nodes=v.reconstruct(self.e)
        self.e["c1"]["merged_lib"]["research_exports"]=7
        self.assertRaisesRegex(ValueError,"exact parent",v.c1,self.e,nodes)

    def test_original_return_codes(self):
        nodes=v.reconstruct(self.e)
        self.e["c1"]["gates"]["tests"]["rc"]=0
        self.assertRaisesRegex(ValueError,"gate results",v.c1,self.e,nodes)

    def test_different_tests(self):
        nodes=v.reconstruct(self.e)
        self.e["historical"]["logs"][2]["cases"].pop()
        self.assertRaisesRegex(ValueError,"case selection",v.old_commands,self.e,nodes)

    def test_historical_clause(self):
        self.e["historical"]["logs"][1]["record"]["rc"]=1
        self.assertRaisesRegex(ValueError,"historical selector",v.old_commands,self.e,v.reconstruct(self.e))

    def test_four_observed_subtrees(self):
        for directory, entries in self.e["helper_trees"].items():
            data=b"".join((mode+" "+blob+" 0\t"+name+"\0").encode() for name,(mode,blob) in entries.items())
            root, seen = p.index(data)
            self.assertEqual(seen,entries)
            self.assertEqual(v.lookup(self.e["frontier"],directory),["40000",root])

    def test_optional_tracked_index(self):
        if index_file is None:
            self.skipTest("optional archival index")
        rows=[]
        for line in index_file.read_bytes().splitlines():
            mode,kind,h,size,path = line.split(b"\t",4)
            if kind==b"blob":
                rows.append(mode+b" "+h+b" 0\t"+path+b"\0")
        h,entries = p.index(b"".join(rows))
        self.assertEqual(len(entries),22068)
        self.assertEqual(h,"fd057bde6e18e0f4f7029708367744ac927b849a")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--historical-index",type=Path)
    index_file=ap.parse_args().historical_index
    unittest.main(argv=[sys.argv[0]])
