"""Complete-object byte conservation controls; no model or real input is used."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from derive_objects import derive

def pin(data):
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())

class ObjectTests(unittest.TestCase):
    def fixture(self, root):
        pairs=[("inputs/hidden/fit_"+str(i)+".npz", bytes(range(256))*i) for i in range(1,6)]
        pairs += [("inputs/model.gz",b"complete model bytes"),
                  ("ORIGINAL_PROTOCOL.json",b'{"complete":true}\n')]
        archive=root/"source.zip"
        with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for name,data in pairs:z.writestr(name,data)
        members=[dict(path=name,**pin(data)) for name,data in pairs]
        manifest_data=(json.dumps(dict(archive=pin(archive.read_bytes()),members=members))+"\n").encode()
        manifest=root/"manifest.json"
        manifest.write_bytes(manifest_data)
        contract=dict(source_archive=pin(archive.read_bytes()),source_manifest=pin(manifest_data),
            expected_members=7,expected_total_member_bytes=sum(len(data) for _,data in pairs),
            profile_max_file_bytes=33554432,
            whole_members=[dict(member=name,object="fit_"+str(i+1)+".npz")
                           for i,(name,_) in enumerate(pairs[:5])],
            remainder_object="OTHER_INPUTS.zip",expected_remainder_members=2,
            expected_object_count=6)
        return archive,manifest,contract,pairs

    def test_all_original_bytes_occur_once_without_fragmentation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive,manifest,contract,pairs=self.fixture(root)
            result=derive(archive,manifest,root/"out",contract)
            decoded={}
            for obj in result["objects"]:
                raw=(root/"out"/obj["name"]).read_bytes()
                self.assertEqual({k:obj[k] for k in ("bytes","sha256")},pin(raw))
            for record in result["coverage"]:
                path=root/"out"/record["object"]
                if record["zip_member"] is None:
                    decoded[record["path"]]=path.read_bytes()
                else:
                    with zipfile.ZipFile(path) as z:decoded[record["path"]]=z.read(record["zip_member"])
            self.assertEqual(decoded,dict(pairs))
            self.assertEqual(len(result["objects"]),6)
            self.assertEqual(len(result["coverage"]),len(decoded))
            self.assertTrue(result["file_limit_eligible"])

    def test_wrong_archive_or_manifest_is_rejected_and_preserved(self):
        for which in ("archive","manifest"):
            with self.subTest(which=which),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);archive,manifest,contract,_=self.fixture(root)
                path=archive if which=="archive" else manifest
                data=bytearray(path.read_bytes());data[0]^=1;path.write_bytes(data)
                with self.assertRaises(ValueError):
                    derive(archive,manifest,root/"out",contract)
                self.assertTrue((root/"out"/"DERIVATION_FAILURE.json").is_file())
                self.assertFalse((root/"out"/"OBJECTS_MANIFEST.json").exists())

    def test_missing_whole_file_or_duplicate_object_never_becomes_partial_success(self):
        for change in ("missing","duplicate"):
            with self.subTest(change=change),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);archive,manifest,contract,_=self.fixture(root)
                if change=="missing":contract["whole_members"][0]["member"]="missing.npz"
                else:contract["whole_members"][1]["object"]=contract["whole_members"][0]["object"]
                with self.assertRaises(ValueError):
                    derive(archive,manifest,root/"out",contract)
                self.assertFalse((root/"out"/"OBJECTS_MANIFEST.json").exists())

    def test_limit_failure_keeps_six_complete_objects(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive,manifest,contract,pairs=self.fixture(root)
            contract["profile_max_file_bytes"]=1
            result=derive(archive,manifest,root/"out",contract)
            self.assertFalse(result["file_limit_eligible"])
            self.assertTrue(result["not_a_job_admission"])
            self.assertEqual(len(result["objects"]),6)
            self.assertEqual((root/"out"/"fit_5.npz").read_bytes(),pairs[4][1])

    def test_preexisting_output_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive,manifest,contract,_=self.fixture(root)
            out=root/"out";out.mkdir();(out/"sentinel").write_bytes(b"existing")
            with self.assertRaises(FileExistsError):derive(archive,manifest,out,contract)
            self.assertEqual([(p.name,p.read_bytes()) for p in out.iterdir()],[("sentinel",b"existing")])

    def test_failure_receipt_cannot_mask_primary_hash_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive,manifest,contract,_=self.fixture(root)
            contract["source_archive"]["sha256"]="0"*64
            with patch("derive_objects.create_json",side_effect=OSError("full disk")):
                with self.assertRaisesRegex(ValueError,"archive pin"):
                    derive(archive,manifest,root/"out",contract)

if __name__=="__main__":
    unittest.main()
