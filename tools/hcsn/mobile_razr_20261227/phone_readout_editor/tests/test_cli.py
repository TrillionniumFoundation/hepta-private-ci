"""Exercise real CLI processes and create-only output behavior on local fixtures."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_multi_example_edit import case, ROOT


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.folder=Path(self.directory.name)
        self.original,self.request,self.candidate,self.report=[self.folder/name for name in
            ("original.f32le","request.json","candidate.f32le","report.json")]
        self.fixture=case();self.original.write_bytes(self.fixture[0])
        self.data={"schema":"hepta.phone-stem.frozen-edit-request.v1",
          "original_sha256":hashlib.sha256(self.fixture[0]).hexdigest(),
          **dict(zip(("features","targets","mask","protection"),self.fixture[1:5])),
          **self.fixture[5]}

    def invoke(self,*,digest=None,candidate=None,payload=None):
        raw=payload if payload is not None else json.dumps(self.data,allow_nan=False).encode()
        self.request.write_bytes(raw)
        q=subprocess.run([sys.executable,str(ROOT/"tools/propose_edit.py"),
          "--request",str(self.request),"--request-sha256",digest or hashlib.sha256(raw).hexdigest(),
          "--original",str(self.original),"--candidate",str(candidate or self.candidate),
          "--report",str(self.report)],capture_output=True,text=True)
        self.assertEqual(self.original.read_bytes(),self.fixture[0])
        self.assertFalse(list(self.folder.glob(".hepta-readout-*")))
        return q

    def test_accepted_creates_distinct_candidate_and_bound_report(self):
        q=self.invoke();self.assertEqual(q.returncode,0,q.stderr)
        result=json.loads(self.report.read_bytes());raw=self.candidate.read_bytes()
        self.assertTrue(result["accepted"] and result["candidate_written"])
        self.assertNotEqual(raw,self.fixture[0])
        self.assertEqual(result["candidate_sha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["original_sha256"],hashlib.sha256(self.original.read_bytes()).hexdigest())
        self.assertFalse(result["business_adoption_allowed"] or result["original_written"])

    def test_rejected_heldout_writes_report_without_candidate(self):
        self.data["validation"][0]["expected_head"]=22
        q=self.invoke();self.assertEqual(q.returncode,2,q.stderr)
        result=json.loads(self.report.read_bytes())
        self.assertEqual(result["rejection_code"],"HELDOUT_ACTION_FAILED")
        self.assertFalse(self.candidate.exists())
        self.assertTrue(result["proposal"]["original_preserved_on_rejection"])

    def test_existing_candidate_is_never_overwritten(self):
        self.candidate.write_bytes(b"unrelated existing file")
        q=self.invoke();self.assertEqual(q.returncode,3,q.stderr)
        self.assertEqual(self.candidate.read_bytes(),b"unrelated existing file")
        result=json.loads(self.report.read_bytes())
        self.assertEqual(result["rejection_code"],"CANDIDATE_OUTPUT_ERROR")
        self.assertFalse(result["candidate_written"])

    def test_existing_report_creates_no_candidate(self):
        self.report.write_bytes(b"existing report")
        q=self.invoke();self.assertEqual(q.returncode,3)
        self.assertEqual(self.report.read_bytes(),b"existing report")
        self.assertFalse(self.candidate.exists())

    def test_original_cannot_be_selected_as_output(self):
        q=self.invoke(candidate=self.original);self.assertEqual(q.returncode,3)
        self.assertIn("INPUT_AND_OUTPUT_PATHS_MUST_BE_DISTINCT",q.stderr)
        self.assertFalse(self.candidate.exists() or self.report.exists())

    def test_frozen_request_and_original_sha_are_verified(self):
        q=self.invoke(digest="0"*64);self.assertEqual(q.returncode,2)
        self.assertEqual(json.loads(self.report.read_bytes())["rejection_code"],"FROZEN_REQUEST_SHA256_MISMATCH")
        self.assertFalse(self.candidate.exists())
        self.report.unlink();self.data["original_sha256"]="0"*64
        q=self.invoke();self.assertEqual(q.returncode,2)
        self.assertEqual(json.loads(self.report.read_bytes())["rejection_code"],"ORIGINAL_SHA256_MISMATCH")
        self.assertFalse(self.candidate.exists())

    def test_duplicate_json_keys_rejected(self):
        q=self.invoke(payload=b'{"schema":"one","schema":"two"}')
        self.assertEqual(q.returncode,2)
        self.assertEqual(json.loads(self.report.read_bytes())["rejection_code"],"DUPLICATE_JSON_KEY")
        self.assertFalse(self.candidate.exists())

    @unittest.skipIf(os.name!="posix" or getattr(os,"geteuid",lambda:0)()==0,
                     "Requires POSIX directory permissions without root bypass")
    def test_published_candidate_reported_when_temp_cleanup_loses_permission(self):
        raw=json.dumps(self.data).encode();self.request.write_bytes(raw)
        script='''import importlib.util,sys\nfrom pathlib import Path\nsource=sys.argv[1];args=sys.argv[2:]\nspec=importlib.util.spec_from_file_location("cli",source);cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)\nfolder=Path(args[args.index("--candidate")+1]).parent\nlink=cli.os.link\ndef lose_write_permission(*a,**kw):\n link(*a,**kw);folder.chmod(0o500)\ncli.os.link=lose_write_permission\nsys.argv=[source]+args\ntry:code=cli.main()\nfinally:folder.chmod(0o700)\nraise SystemExit(code)\n'''
        q=subprocess.run([sys.executable,"-c",script,str(ROOT/"tools/propose_edit.py"),
          "--request",str(self.request),"--request-sha256",hashlib.sha256(raw).hexdigest(),
          "--original",str(self.original),"--candidate",str(self.candidate),
          "--report",str(self.report)],capture_output=True,text=True)
        self.assertEqual(q.returncode,3,q.stderr)
        result=json.loads(self.report.read_bytes())
        self.assertEqual(result["rejection_code"],"PUBLISHED_CANDIDATE_CLEANUP_ERROR")
        self.assertTrue(result["candidate_written"])
        self.assertEqual(result["candidate_sha256"],hashlib.sha256(self.candidate.read_bytes()).hexdigest())
        self.assertTrue(Path(result["temporary_path"]).samefile(self.candidate))
        self.assertFalse(result["temporary_cleanup_known"])
        self.assertEqual(self.original.read_bytes(),self.fixture[0])


if __name__=="__main__":
    unittest.main(verbosity=2)
