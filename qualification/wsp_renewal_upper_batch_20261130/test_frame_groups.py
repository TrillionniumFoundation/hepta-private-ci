"""Byte-storage controls only: no model, numerical DP, seed or old suite."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib
import frame_groups as F
from test_world_groups import complete


class FrameControls(unittest.TestCase):
    def test_lossless_raw_and_compressed_codec_preserve_exact_words(self):
        for raw,codec in ((b"\0",0),(b"\0"*12000,1),(bytes.fromhex("0000000000000080")*400,1)):
            work={};frame=F.encode(0,raw,work,lambda:None)
            self.assertEqual(F.HEADER.unpack(frame[:F.HEADER.size])[4],codec)
            self.assertEqual(F.decode(frame,work,lambda:None),(0,raw))
            self.assertEqual((work["whole_world_compressions_completed"],work["whole_world_decodes_completed"]),(1,1))
        raw=b"x";stored=zlib.compress(raw)+b"trailing"
        header=F.HEADER.pack(b"WF01",0,1,len(stored),1,hashlib.sha256(raw).digest(),hashlib.sha256(stored).digest())
        frame=header+stored+hashlib.sha256(header+stored).digest()
        with self.assertRaisesRegex(ValueError,"single bounded"):F.decode(frame,{},lambda:None)

    def test_complete512_files_written_once_and_final_full_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"out";work={};g=F.Groups(root,work)
            for index in range(512):
                raw=complete(root,index);g.commit(index)
                self.assertFalse((root/"CURRENT_WORLD.bin").read_bytes())
            result=g.finish({"manufactured_storage_only":True})
            self.assertEqual((result["worlds"],result["group_files"],len(list(root.iterdir()))),(512,29,32))
            total=sum((root/f"GROUP_{i:02}.frames").stat().st_size for i in range(29))
            self.assertEqual(total,result["group_total_bytes"])
            self.assertEqual(work["frame_group_bytes_written"],total)
            self.assertEqual(work["frame_append_bytes_verified"]+29*len(F.MAGIC),total)
            self.assertEqual(work["frame_final_bytes_verified"],total)
            self.assertEqual(work["whole_world_compressions_completed"],512)
            self.assertEqual(work["whole_world_decodes_completed"],1024)
            records=[json.loads(x) for x in (root/"LEDGER.jsonl").read_bytes().splitlines()]
            self.assertEqual(len(records),1026)
            self.assertEqual(records[-1]["event"],"BATCH_COMPLETED")
            self.assertLess((root/"LEDGER.jsonl").stat().st_size,4<<20)
            with self.assertRaisesRegex(ValueError,"active"):g.finish({})
            print("manufactured512_storage",json.dumps(dict(files=32,group_bytes=total,
                ledger_bytes=(root/"LEDGER.jsonl").stat().st_size,work=work),sort_keys=True))

    def test_actual_group_fsync_lost_ack_preserves_current_and_uncommitted_tail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"out";g=F.Groups(root,{})
            raw=complete(root,0);original=F.os.fsync
            def lost(fd):
                original(fd)
                if os.readlink("/proc/self/fd/"+str(fd)).endswith(".frames"):
                    raise OSError("group fsync acknowledged late")
            with patch.object(F.os,"fsync",lost):
                with self.assertRaisesRegex(OSError,"acknowledged"):g.commit(0)
            self.assertTrue(g.failed)
            self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),raw)
            manifest=json.loads((root/"MANIFEST.json").read_bytes())
            self.assertEqual(manifest["worlds"],[])
            actual=(root/"GROUP_00.frames").read_bytes()
            report=F.inspect_group(actual,manifest["groups"][0],[],{})
            self.assertEqual(report["members"],[])
            self.assertEqual(report["tail_status"],"UNCOMMITTED")
            self.assertFalse(report["scientific_resume_authorized"])
            with self.assertRaisesRegex(ValueError,"active"):g.commit(0)

    def test_manifest_then_ledger_lost_ack_keeps_original_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"out";g=F.Groups(root,{})
            raw=complete(root,0);original=g._event
            def lost(event,**fields):
                original(event,**fields)
                if event=="WORLD_GROUPED":raise OSError("ledger acknowledgement lost")
            with patch.object(g,"_event",lost):
                with self.assertRaisesRegex(OSError,"lost"):g.commit(0)
            manifest=json.loads((root/"MANIFEST.json").read_bytes())
            self.assertEqual(len(manifest["worlds"]),1)
            self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),raw)
            report=F.inspect_group((root/"GROUP_00.frames").read_bytes(),manifest["groups"][0],manifest["worlds"],{})
            self.assertEqual((report["tail_status"],len(report["members"])),("EMPTY",1))
            self.assertTrue(g.failed)
            self.assertEqual(g.work.get("frame_commits_completed",0),0)

    def test_cold_committed_prefix_and_torn_tail_are_not_scientific_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"out";g=F.Groups(root,{})
            complete(root,0);g.commit(0);raw=complete(root,1)
            extra=F.encode(1,raw,{},lambda:None)[:73]
            with (root/"GROUP_00.frames").open("ab") as stream:
                stream.write(extra);stream.flush();os.fsync(stream.fileno())
            m=json.loads((root/"MANIFEST.json").read_bytes())
            stored=(root/"GROUP_00.frames").read_bytes()
            report=F.inspect_group(stored,m["groups"][0],m["worlds"],{})
            self.assertEqual((len(report["members"]),report["tail_bytes"],report["tail_sha256"]),(1,73,F.J.digest(extra)))
            self.assertFalse(report["scientific_resume_authorized"])
            corrupted=bytearray(stored);corrupted[len(F.MAGIC)+17]^=1
            with self.assertRaisesRegex(ValueError,"identity"):F.inspect_group(bytes(corrupted),m["groups"][0],m["worlds"],{})

    def test_caps_and_budget_fail_before_clear_or_any_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"out";g=F.Groups(root,{});raw=complete(root,0)
            with patch.object(F,"GROUP_TOTAL",1):
                with self.assertRaisesRegex(ValueError,"capacity"):g.commit(0)
            self.assertEqual((root/"CURRENT_WORLD.bin").read_bytes(),raw);self.assertTrue(g.failed)
        with tempfile.TemporaryDirectory() as tmp:
            g=F.Groups(Path(tmp)/"out",{})
            def exhausted():raise TimeoutError("fixed budget")
            g.budget=exhausted
            with self.assertRaises(TimeoutError):g._event("MODEL_CONTEXT_STARTED")
            self.assertTrue(g.failed)
        with tempfile.TemporaryDirectory() as tmp:
            g=F.Groups(Path(tmp)/"out",{"x":0});g.work["x"]=-1
            with self.assertRaisesRegex(ValueError,"bounded"):g._event("MODEL_CONTEXT_STARTED")
            self.assertTrue(g.failed)


if __name__=="__main__":unittest.main()
