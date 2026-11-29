"""Synthetic input and artifact identity controls, without model execution."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import scientific_entry as entry
import owned_launcher as launcher


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fixture(root, duplicate=False, corrupt=False):
    source=root/"source";source.mkdir()
    hidden={f"inputs/hidden/fit_{f}.npz":f"hidden_{f}.npz" for f in (11,23,37,53,71)}
    members=[dict(path=p,bytes=3,sha256=sha(b"old")) for p in hidden]
    rest=[dict(path=f"aux/{i}.json",bytes=2,sha256=sha(b"{}")) for i in range(173)]
    members+=rest
    for alias in hidden.values():(source/alias).write_bytes(b"old")
    with zipfile.ZipFile(source/"OTHER173.zip","x") as archive:
        for row in rest:archive.writestr(row["path"],b"{}")
        if duplicate:archive.writestr(rest[0]["path"],b"{}")
    paths=sorted(source.iterdir())
    pins=[dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in paths]
    if corrupt:(source/"hidden_11.npz").write_bytes(b"new")
    return [dict(alias=p.name,path=str(p)) for p in paths],dict(objects=pins),members


def delivery_fixture(root, wrong_member=False, rejected=False):
    attempt=root/"attempt";attempt.mkdir()
    protocol="1"*64
    study=sha(b"hepta-fixed-b-cell-study-v1\0"+bytes.fromhex(protocol))
    ledger=json.dumps(dict(job_index=1,study_identity=study,parents=[])).encode()
    receipt=json.dumps(dict(job_index=1,study_identity=study,completion="NORMAL_COMPLETION",
        protocol_sha256=protocol,attempt_ledger_sha256=sha(ledger))).encode()
    (attempt/"JOB_RECEIPT.json").write_bytes(receipt)
    (attempt/"ATTEMPT_LEDGER.json").write_bytes(ledger)
    with zipfile.ZipFile(root/"RESULTS.zip","x") as archive:
        archive.writestr("JOB_RECEIPT.json",b"wrong" if wrong_member else receipt)
        archive.writestr("ATTEMPT_LEDGER.json",ledger)
    pin=lambda raw:dict(bytes=len(raw),sha256=sha(raw))
    summary=dict(job_index=1,study_identity=study,scientific_completion="NORMAL_COMPLETION",
        qualified_before_summary_write=not rejected,cleanup_qualified=True,packaging_error=None,
        complete_results_zip=pin((root/"RESULTS.zip").read_bytes()),
        job_receipt=pin(receipt),attempt_ledger=pin(ledger))
    (root/"SUMMARY.json").write_text(json.dumps(summary))
    return protocol


class StagingTests(unittest.TestCase):
    def test_all178_complete_members_and_six_unfragmented_objects(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);objects,transport,members=fixture(root);work={}
            result=entry.stage(root/"objects",root/"data",objects,transport,members,lambda:None,work)
            self.assertEqual(result["member_writes"],178)
            self.assertEqual(result["object_reads"],6)
            self.assertEqual(len(list((root/"data").rglob("*.npz"))),5)
            for row in members:
                self.assertEqual(sha((root/"data"/row["path"]).read_bytes()),row["sha256"])

    def test_duplicate_auxiliary_member_refuses_before_member_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);objects,transport,members=fixture(root,duplicate=True);work={}
            with self.assertRaises(ValueError):
                entry.stage(root/"objects",root/"data",objects,transport,members,lambda:None,work)
            self.assertEqual(work["member_writes"],0)

    def test_complete_object_corruption_preserves_attempted_count(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);objects,transport,members=fixture(root,corrupt=True);work={}
            with self.assertRaises(ValueError):
                entry.stage(root/"objects",root/"data",objects,transport,members,lambda:None,work)
            self.assertGreater(work["object_reads_attempted"],work["object_reads"])
            self.assertEqual(work["member_writes"],0)

    def test_preexisting_normalized_directory_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);objects,transport,members=fixture(root)
            data=root/"data";data.mkdir();(data/"old").write_bytes(b"old")
            with self.assertRaises(FileExistsError):
                entry.stage(root/"objects",data,objects,transport,members,lambda:None)
            self.assertEqual((data/"old").read_bytes(),b"old")


class DeliveryTests(unittest.TestCase):
    def test_interpreter_symlink_binds_actual_target_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);target=root/"python-real";target.write_bytes(b"ELF fixture")
            alias=root/"python";alias.symlink_to(target.name)
            self.assertEqual(launcher.interpreter(alias,sha(target.read_bytes())),str(target))
            with self.assertRaises(ValueError):launcher.interpreter(alias,"0"*64)

    def test_complete_four_artifact_binding(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);protocol=delivery_fixture(root)
            pins=launcher.delivery(root,1,protocol)
            self.assertEqual(set(pins),{"RESULTS.zip","SUMMARY.json","JOB_RECEIPT.json","ATTEMPT_LEDGER.json"})
            self.assertTrue(all(len(x["sha256"])==64 for x in pins.values()))

    def test_correct_whole_zip_hash_cannot_hide_wrong_scientific_member(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);protocol=delivery_fixture(root,wrong_member=True)
            with self.assertRaises(ValueError):launcher.delivery(root,1,protocol)

    def test_external_success_cannot_replace_failed_scientific_close(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);protocol=delivery_fixture(root,rejected=True)
            with self.assertRaises(ValueError):launcher.delivery(root,1,protocol)


if __name__=="__main__":unittest.main()
