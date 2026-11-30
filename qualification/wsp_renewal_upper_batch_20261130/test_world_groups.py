"""Manufactured complete-world files; no model inputs or scientific entropy."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import numpy as np
import world_journal as J
import world_groups as G


def complete(root,index):
    graph={"index":index};hidden=np.array([[float(index),-0.]],dtype=np.float64)
    j=J.Journal(Path(root)/"CURRENT_WORLD.bin",index,{"manufactured":index},{})
    j.register("graph",graph);j.register("hidden",hidden)
    prefix=dict(graph=graph,hidden=hidden,exact_certificates={},raw={},reports={},
        result={"manufactured_complete":index},checkpoint={"stage":"WORLD_COMPLETED"})
    j(prefix);j.close()
    return (Path(root)/"CURRENT_WORLD.bin").read_bytes()


class GroupControls(unittest.TestCase):
    def test_complete_bytes_greedy_grouping_and_fixed_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"output";work={};g=G.Groups(root,work)
            first=complete(root,0);addition=len(first)+76+2*len("world_0000.bin")
            with patch.object(G,"GROUP_CAP",22+addition):
                g.commit(0);self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),b"")
                second=complete(root,1);g.commit(1)
            self.assertEqual(len(list(root.iterdir())),32)
            self.assertEqual([x["group"] for x in g.manifest["worlds"]],["GROUP_00.zip","GROUP_01.zip"])
            for i,raw in enumerate((first,second)):
                with zipfile.ZipFile(root/f"GROUP_{i:02}.zip") as archive:
                    self.assertEqual(archive.read(f"world_{i:04}.bin"),raw)
            self.assertEqual(work["group_commits_completed"],2)
            with self.assertRaisesRegex(ValueError,"all512"):g.finish({})

    def test_replace_then_lost_ack_preserves_current_and_started_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"output";g=G.Groups(root,{});raw=complete(root,0)
            actual=G.os.replace
            def lose(src,dst):
                actual(src,dst)
                if Path(src).name=="GROUP.pending":raise OSError("lost acknowledgement after rename")
            with patch.object(G.os,"replace",lose):
                with self.assertRaises(OSError):g.commit(0)
            self.assertTrue(g.failed);self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),raw)
            with zipfile.ZipFile(root/"GROUP_00.zip") as archive:self.assertEqual(archive.read("world_0000.bin"),raw)
            self.assertEqual(json.loads((root/"LEDGER.json").read_bytes())["events"][-1]["event"],"GROUP_REPLACEMENT_STARTED")
            with self.assertRaisesRegex(ValueError,"active"):g.commit(0)

    def test_manifest_committed_but_ledger_ack_lost_never_clears_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"output";g=G.Groups(root,{});raw=complete(root,0);actual=g._metadata
            def lose(name,value):
                actual(name,value)
                if name=="LEDGER.json" and value["events"][-1]["event"]=="WORLD_GROUPED":
                    raise OSError("lost acknowledgement after ledger fsync")
            with patch.object(g,"_metadata",lose):
                with self.assertRaises(OSError):g.commit(0)
            self.assertTrue(g.failed);self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),raw)
            self.assertEqual(len(json.loads((root/"MANIFEST.json").read_bytes())["worlds"]),1)
            self.assertEqual(g.work.get("group_commits_completed",0),0)

    def test_partial_world_caps_and_existing_directory_fail_without_discard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"output";g=G.Groups(root,{})
            with self.assertRaises(FileExistsError):G.Groups(root,{})
            raw=complete(root,0)
            with (root/"CURRENT_WORLD.bin").open("ab") as f:f.write(b"incomplete")
            preserved=(root/"CURRENT_WORLD.bin").read_bytes()
            with self.assertRaisesRegex(ValueError,"complete successful"):g.commit(0)
            self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),preserved)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"output";g=G.Groups(root,{});raw=complete(root,0)
            with patch.object(G,"GROUP_TOTAL_CAP",1):
                with self.assertRaisesRegex(ValueError,"retention budget"):g.commit(0)
            self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),raw)
            self.assertFalse((root/"GROUP.pending").exists())


if __name__=="__main__":unittest.main()
