"""Owned packaging controls only; synthetic bytes are not model experiments."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import pack_inputs

class PackTests(unittest.TestCase):
    def inputs(self, root, pairs):
        bindings = []
        for index, (name, data) in enumerate(pairs):
            source = root / ("source"+str(index))
            source.write_bytes(data)
            bindings.append((source, dict(path=name, bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest())))
        return bindings

    def test_roundtrip_preserves_whole_content_and_reports_real_compressed_size(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pairs = [("inputs/model.bin", b"\x00\xff"*1000), ("bank/result.json", b'{"x":1}\n')]
            result = pack_inputs.pack(self.inputs(root, pairs), root/"out", {"synthetic":True})
            archive = root/"out"/result["archive"]["path"]
            with zipfile.ZipFile(archive) as bundle:
                self.assertEqual([(name,bundle.read(name)) for name in bundle.namelist()], pairs)
                self.assertEqual([bundle.getinfo(name).compress_size for name,_ in pairs],
                                 [x["compressed_bytes"] for x in result["members"]])
            raw = archive.read_bytes()
            self.assertEqual(result["archive"]["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(result["archive"]["bytes"], len(raw))
            self.assertTrue(result["file_limit_eligible"])

    def test_corruption_preserves_failed_owned_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bindings = self.inputs(root, [("a", b"original")])
            bindings[0][0].write_bytes(b"replaced")
            with self.assertRaisesRegex(ValueError, "source content mismatch"):
                pack_inputs.pack(bindings, root/"out", {})
            self.assertTrue((root/"out"/"PACK_FAILURE.json").is_file())
            self.assertFalse((root/"out"/"PACK_MANIFEST.json").exists())

    def test_preexisting_output_is_never_modified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            out = root/"out"
            out.mkdir()
            (out/"sentinel").write_bytes(b"keep")
            bindings = self.inputs(root, [("a", b"ok")])
            with self.assertRaises(FileExistsError):
                pack_inputs.pack(bindings, out, {})
            self.assertEqual([(p.name,p.read_bytes()) for p in out.iterdir()], [("sentinel",b"keep")])

    def test_oversize_keeps_complete_zip_and_does_not_claim_admission(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bindings = self.inputs(root, [("a", b"all data preserved")])
            with patch("pack_inputs.PROFILE_LIMIT", 1):
                result = pack_inputs.pack(bindings, root/"out", {})
            self.assertEqual(result["status"], "COMPLETE_EXCEEDS_CURRENT_FILE_LIMIT")
            self.assertFalse(result["file_limit_eligible"])
            self.assertTrue(result["not_a_job_admission"])
            with zipfile.ZipFile(root/"out"/"MINIMAL_INPUTS.zip") as bundle:
                self.assertEqual(bundle.read("a"), b"all data preserved")

    def test_duplicate_escaping_member_and_final_symlink_reject(self):
        for names in [("a","a"),("../a","b"),("a//b","b")]:
            with self.subTest(names=names), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with self.assertRaises(ValueError):
                    pack_inputs.pack(self.inputs(root, [(names[0],b"x"),(names[1],b"y")]),
                                     root/"out", {})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bindings = self.inputs(root, [("a",b"x")])
            link = root/"link"
            link.symlink_to(bindings[0][0])
            with self.assertRaises(OSError):
                pack_inputs.pack([(link,bindings[0][1])], root/"out", {})

    def test_failure_record_write_does_not_replace_primary_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bindings = self.inputs(root, [("a",b"x")])
            bindings[0][0].write_bytes(b"y")
            with patch("pack_inputs.create_json", side_effect=OSError("no space")):
                with self.assertRaisesRegex(ValueError, "source content mismatch"):
                    pack_inputs.pack(bindings, root/"out", {})

if __name__ == "__main__":
    unittest.main()
