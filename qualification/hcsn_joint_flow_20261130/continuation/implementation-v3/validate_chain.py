"""Regression fixtures for sequential science handoff and immutable research receipts."""
import contextlib
import io
import json
import select
import subprocess
import sys
import threading
import time
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import continue_study as cs
import study_records as sr
import publish_rounds as pr


class ResearchFixture(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.index=self.root/"session-index.jsonl"
        self.index.touch()
        self.base=self.row(1,1.1)
        self.prefix=sr.sha(self.index.read_bytes())

    def row(self, n, seconds, accepted=True):
        folder=self.root/"rounds"/str(n).zfill(4)
        work=folder/"work";work.mkdir(parents=True)
        note=("Summary of a validated result in a deterministic fixture. "*3).encode()
        (folder/"conclusion.md").write_bytes(note)
        code=b"print(184)\n"
        (work/"method.py").write_bytes(code)
        data=os.urandom(800000) if n==1 else b'{"result":184}\n'
        (work/"result.npz").write_bytes(data)
        row=dict(round=n,elapsed_seconds=seconds,accepted=accepted,exit_code=0 if accepted else 1,
                 evidence={"method.py":sr.sha(code),"result.npz":sr.sha(data)},summary_sha256=sr.sha(note),
                 when="2026-11-30T00:00:00Z")
        with self.index.open("ab") as f:f.write((json.dumps(row)+"\n").encode())
        return row

    def journal(self,root):
        return sr.read_journal(root,1,self.prefix,1100)

    def test_prefix_first_crossing_and_rehash(self):
        self.row(2,9.0,False);self.row(3,2.0)
        with self.index.open("ab") as f:f.write(b'{"partial"')
        lines,rows=self.journal(self.root)
        gate=sr.verified_gate(self.root,lines,rows,3000)
        self.assertEqual(gate["crossing_round"],3)
        self.assertEqual(gate["accepted_ms"],3100)
        self.assertEqual(gate["verified_evidence_files"],4)
        self.assertIsNone(sr.verified_gate(self.root,lines,rows,3101))
        (self.root/"rounds/0003/work/method.py").write_text("changed")
        with self.assertRaises(ValueError):sr.verified_gate(self.root,lines,rows,3000)
        self.index.write_bytes(b" "+self.index.read_bytes())
        with self.assertRaises(ValueError):self.journal(self.root)

    def test_reproduction_recovery_and_corruption(self):
        a=sr.snapshot_for_round(self.root,self.base,self.root/"a",1100,self.prefix)
        b=sr.snapshot_for_round(self.root,self.base,self.root/"b",1100,self.prefix)
        first=sr.repository_payload(a)
        self.assertEqual(first,sr.repository_payload(b))
        joined=b"".join(value for key,value in first.items() if key.startswith("reproduction.zip.part"))
        with zipfile.ZipFile(io.BytesIO(joined)) as z:
            for name,data in sr.evidence(self.root,self.base):
                self.assertEqual(z.read(name),data)
        self.assertGreater(len(first),3)
        self.assertTrue(all(len(blob)<=512000 for blob in first.values()))
        (a/"reproduction.zip.part001").write_bytes(b"changed")
        with self.assertRaises(ValueError):sr.repository_payload(a)

    def test_full_long_conclusion_and_large_manifest(self):
        folder=self.root/"rounds/0001"
        huge=b"test material\n"*41000
        (folder/"conclusion.md").write_bytes(huge)
        self.base["summary_sha256"]=sr.sha(huge)
        bundle=sr.snapshot_for_round(self.root,self.base,self.root/"big",1100,self.prefix)
        meta=json.loads((bundle/"manifest.json").read_text())
        meta["fixture_additional_metadata"]="x"*520000
        original_manifest=sr.wire_json(meta)
        (bundle/"manifest.json").write_bytes(original_manifest)
        shipped=sr.repository_payload(bundle)
        self.assertTrue(all(len(value)<=512000 for value in shipped.values()))
        index=json.loads(shipped["manifest.json"])
        self.assertEqual(b"".join(shipped[x["path"]] for x in index["manifest_parts"]),original_manifest)
        packed=b"".join(shipped[x["path"]] for x in meta["capsule_parts"])
        with zipfile.ZipFile(io.BytesIO(packed)) as z:
            self.assertEqual(z.read("conclusion.md"),huge)

    def handoff(self, expect):
        script=self.root/"supervise.py"
        script.write_text("import pathlib\nSECONDS=2\nROOT=pathlib.Path(__file__).parent\ndef run():\n import builtins\n assert SECONDS == 3.0\n builtins.append_research_round()\n return 0\n")
        state=dict()
        def append():
            r=self.row(3,1.1)
            state["launched"]=state.get("launched",0)+1
            return r
        with contextlib.ExitStack() as stack:
            for key,value in dict(ORIGINAL_MS=2000,BASE_MS=1100,FINAL_MS=3000,
                                  SUPERVISOR_SHA=sr.sha(script.read_bytes()),read_journal=self.journal,
                                  wait_for_bound_exit=lambda *args:None).items():
                stack.enter_context(patch.object(cs,key,value))
            stack.enter_context(patch("builtins.append_research_round",append,create=True))
            stack.enter_context(patch.object(cs.subprocess,"check_output",return_value=""))
            stack.enter_context(patch.dict(os.environ))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            self.assertEqual(cs.continue_original(self.root,0,"fixture"),expect)
        return state,self.root/"continuation-state"

    def test_missed_original_gate_does_not_start_investigator(self):
        state,area=self.handoff(2)
        self.assertFalse(state)
        self.assertFalse((area/"original-gate.json").exists())

    def test_actual_separate_gate_handoff(self):
        self.row(2,1.0)
        state,area=self.handoff(0)
        self.assertEqual(state,{"launched":1})
        original=json.loads((area/"original-gate.json").read_text())
        new=json.loads((area/"new-work-gate.json").read_text())
        self.assertEqual(original["crossing_round"],2);self.assertEqual(new["crossing_round"],3)
        self.assertEqual(sr.sha((area/"original-gate-index.jsonl").read_bytes()),original["index_prefix_sha256"])


    def test_kernel_descriptor_without_context_manager(self):
        class Descriptor:
            def __init__(self):self.closed=False
            def control(self,changes,maxevents,timeout):return []
            def close(self):self.closed=True
        with contextlib.ExitStack() as ctx:
            ds=[Descriptor(),Descriptor()]
            ctx.enter_context(patch.object(select,"kqueue",side_effect=ds,create=True))
            ctx.enter_context(patch.object(select,"kevent",return_value=None,create=True))
            for attr in ("KQ_FILTER_PROC","KQ_FILTER_VNODE","KQ_EV_ADD","KQ_EV_CLEAR","KQ_NOTE_EXIT",
                         "KQ_NOTE_WRITE","KQ_NOTE_DELETE","KQ_NOTE_RENAME"):
                ctx.enter_context(patch.object(select,attr,1,create=True))
            ctx.enter_context(patch.object(cs,"identity",return_value="test-owner"))
            cs.wait_for_bound_exit(1,Path("fixture"),"test-owner")
            self.under_fixture_archive(ctx,1100)
            pr.archive(self.root)
            self.assertTrue(all(d.closed for d in ds))

    def under_fixture_archive(self, ctx, threshold):
        src=self.root/"supervise.py";src.write_text("fixture")
        for key,val in dict(BASE_ROWS=1,BASE_MS=1100,FINAL_MS=threshold,ORIGINAL_MS=10000,
                            read_journal=self.journal,SUPERVISOR_SHA=sr.sha(src.read_bytes())).items():
            ctx.enter_context(patch.object(pr,key,val))
        ctx.enter_context(patch.object(pr,"publish",return_value={"status":"fixture_readback"}))
        ctx.enter_context(contextlib.redirect_stdout(io.StringIO()))

    @unittest.skipUnless(hasattr(select,"kqueue"),"requires macOS/BSD kernel event queue")
    def test_real_kernel_exit_and_journal_write(self):
        transient=self.root/"temporary_owner.py"
        ready = self.root / "ready"
        release = self.root / "release"
        transient.write_text(
            "from pathlib import Path\nimport time\n"
            "root=Path(__file__).parent\n(root/'ready').touch()\n"
            "until=time.monotonic()+20\n"
            "while not (root/'release').exists() and time.monotonic()<until: time.sleep(.02)\n"
        )
        with subprocess.Popen([sys.executable,"-u",str(transient)]) as child:
            try:
                deadline=time.monotonic()+12
                while not ready.exists() and time.monotonic()<deadline:
                    time.sleep(.02)
                self.assertTrue(ready.exists())
                fingerprint=cs.identity(child.pid,transient)
                self.assertTrue(fingerprint)
                cs.wait_for_bound_exit(child.pid,transient,fingerprint,release.touch)
                self.assertTrue(release.exists())
                self.assertEqual(child.wait(timeout=3),0)
            finally:
                release.touch()
        with contextlib.ExitStack() as ctx:
            self.under_fixture_archive(ctx,2100)
            # Existing notebook science remains untouched; only this temporary journal is changed.
            def add_record():
                time.sleep(0.3)
                self.row(2,1.2)
            writer=threading.Thread(target=add_record,daemon=True);writer.start()
            pr.archive(self.root)
            writer.join(timeout=2)
        self.assertTrue((self.root/"continuation-state/remote-readback/0002.json").is_file())
        self.assertTrue((self.root/"continuation-state/remote-readback/new-work-72900.json").is_file())


class GitFixture(unittest.TestCase):
    def test_atomic_readback_and_competing_push(self):
        items={"manifest.json":b"manifest","conclusion.md":b"result"}
        files={key:pr.blob_id(value) for key,value in items.items()}
        state={"pushed":False,"moved":True}
        def api(method,path,body=None,missing=False):
            if path.startswith("contents/"):
                if not state["pushed"]:return None
                if "manifest.json?" in path:return {"sha":files["manifest.json"]}
                return [{"name":k,"sha":v} for k,v in files.items()]
            if path=="git/blobs":
                import base64
                return {"sha":pr.blob_id(base64.b64decode(body["content"]))}
            if method=="GET" and path.startswith("git/ref/"):return {"object":{"sha":"parent"}}
            if method=="GET" and path=="git/commits/parent":return {"tree":{"sha":"base"}}
            if path=="git/trees":return {"sha":"tree"}
            if path=="git/commits":
                self.assertEqual(body["parents"],["parent"]);return {"sha":"new"}
            if method=="PATCH":
                self.assertIs(body["force"],False)
                if state["moved"]:raise RuntimeError("HTTP 422")
                state["pushed"]=True;return {}
            raise AssertionError(path)
        with patch.object(pr,"request",side_effect=api):
            with self.assertRaises(RuntimeError):pr.publish("rounds/0001",items,"manifest.json")
            state["moved"]=False
            self.assertEqual(pr.publish("rounds/0001",items,"manifest.json")["status"],"created_and_read_back")
            self.assertEqual(pr.publish("rounds/0001",items,"manifest.json")["status"],"identical_existing")
            files["conclusion.md"]="changed"
            with self.assertRaises(pr.AlreadyDifferent):pr.publish("rounds/0001",items,"manifest.json")

if __name__=="__main__":unittest.main()
