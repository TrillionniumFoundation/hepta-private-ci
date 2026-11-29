"""Artifact ownership, byte roundtrip and complete-job close controls."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
import zipfile
from unittest.mock import patch
import cell_archive as a


def fixture(root, uncertain=False):
    output=root/"output";output.mkdir()
    ledger=dict(parents=[dict(fit=11,attempt_started=True,child_reaped=True,cleanup_certain=True),
        dict(fit=23,attempt_started=uncertain,child_reaped=False,cleanup_certain=False)])
    lp=a.write(output/"ATTEMPT_LEDGER.json",ledger)
    rp=a.write(output/"JOB_RECEIPT.json",dict(completion="NORMAL_COMPLETION"))
    for fit in (11,23):
        p=output/str(fit);p.mkdir();(p/"PRIVATE.json").write_bytes(b'{"public_fixture":true}')
    stat=output.stat()
    return dict(output=str(output),receipt=rp,ledger=lp,output_identity=[stat.st_dev,stat.st_ino],
        completion="NORMAL_COMPLETION",study_identity="synthetic",job_index=1)


class ArchiveTests(unittest.TestCase):
    def test_exact_bytes_roundtrip_and_unreaped_directory_never_read(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);result=fixture(root)
            delivered=a.package(result,root,dict(monotonic=time.monotonic()),lambda:.01)
            self.assertTrue(delivered["summary"]["qualified_before_summary_write"])
            with zipfile.ZipFile(root/"RESULTS.zip") as archive:
                self.assertIn("11/PRIVATE.json",archive.namelist())
                self.assertNotIn("23/PRIVATE.json",archive.namelist())
                manifest=json.loads(archive.read("ARTIFACT_MEMBERS.json"))
                self.assertEqual(manifest["unconfirmed_directories_excluded"],["23"])
            before=(root/"RESULTS.zip").read_bytes()
            with self.assertRaises(Exception):a.package(result,root,dict(monotonic=time.monotonic()),lambda:.01)
            self.assertEqual((root/"RESULTS.zip").read_bytes(),before)

    def test_unknown_cleanup_cannot_qualify_even_if_caller_says_normal(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);result=fixture(root,uncertain=True)
            with self.assertRaises(RuntimeError):
                a.package(result,root,dict(monotonic=time.monotonic()),lambda:.01)
            self.assertFalse(json.loads((root/"SUMMARY.json").read_text())["cleanup_qualified"])

    def test_tampered_receipt_does_not_become_a_qualified_archive(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);result=fixture(root)
            (Path(result["output"])/"JOB_RECEIPT.json").write_text("{}")
            with self.assertRaises(RuntimeError):
                a.package(result,root,dict(monotonic=time.monotonic()),lambda:.01)
            self.assertFalse((root/"RESULTS.zip").exists())
            self.assertFalse(json.loads((root/"SUMMARY.json").read_text())["qualified_before_summary_write"])

    def test_post_summary_cost_is_in_closing_gate(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);result=fixture(root)
            def cpu():return 481. if (root/"SUMMARY.json").exists() else .01
            with self.assertRaises(TimeoutError):
                a.package(result,root,dict(monotonic=time.monotonic()),cpu)
            self.assertTrue((root/"SUMMARY.json").exists())

    def test_oversize_member_refuses_without_splitting(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);result=fixture(root)
            (Path(result["output"])/"11"/"too_big").write_bytes(bytes(4097))
            with patch.object(a,"FILE_CAP",4096),self.assertRaises(RuntimeError):
                a.package(result,root,dict(monotonic=time.monotonic()),lambda:.01)
            summary=json.loads((root/"SUMMARY.json").read_text())
            self.assertFalse(summary["qualified_before_summary_write"])
            self.assertEqual(summary["packaging_error"],"ValueError")


if __name__=="__main__":unittest.main()
