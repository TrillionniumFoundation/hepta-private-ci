"""Synthetic official-schema records; no provider or remote job is contacted."""
import copy
import hashlib
import io
import json
import unittest
import zipfile
from cell_prior import bind_prior, IDENTITY


def fixture():
    identity={k:"synthetic_"+k for k in IDENTITY}
    receipt=dict(identity,state="succeeded",exit_code=0,cloud_execution_stopped=True,
        cloud_process_group_alive=False,artifact_manifest_size=100,artifact_manifest_sha256="a"*64)
    previous=dict(receipt_bytes=b'{"synthetic":"receipt"}',ledger_bytes=b'{"synthetic":"ledger"}')
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w") as archive:
        archive.writestr("JOB_RECEIPT.json",previous["receipt_bytes"])
        archive.writestr("ATTEMPT_LEDGER.json",previous["ledger_bytes"])
    raw=stream.getvalue()
    job=dict(identity,state="succeeded",submit_attempts=1,code_sha256="synthetic_code",
        cloud_execution_stopped=True,cloud_receipt=receipt,cloud_observation="fresh",
        remote_dir="/synthetic",artifacts={"RESULTS.zip":dict(size=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(),remote_path="/synthetic/work/RESULTS.zip")})
    return job,raw,dict(identity,code_sha256="synthetic_code"),previous


def check(job,raw,expected,previous):
    encoded=json.dumps(job).encode()
    return bind_prior(encoded,hashlib.sha256(encoded).hexdigest(),raw,expected,previous)


class PriorTests(unittest.TestCase):
    def test_stopped_original_identity_and_collected_bytes_are_bound(self):
        job,raw,expected,previous=fixture()
        result=check(job,raw,expected,previous)
        self.assertEqual(result["cloud_observation"],"fresh")
        for field,value in (("exit_code",True),("cloud_process_group_alive",True),
                ("payload_sha256","different")):
            bad=copy.deepcopy(job);bad["cloud_receipt"][field]=value
            with self.assertRaises(ValueError):check(bad,raw,expected,previous)

    def test_manifest_identity_is_lowercase_sha256_not_only_length(self):
        job,raw,expected,previous=fixture()
        for value in ("g"*64,"A"*64,["a"]*64):
            bad=copy.deepcopy(job);bad["cloud_receipt"]["artifact_manifest_sha256"]=value
            with self.assertRaises(ValueError):check(bad,raw,expected,previous)

    def test_matching_caller_receipts_cannot_replace_actual_collected_zip_member(self):
        job,raw,expected,previous=fixture()
        previous=dict(previous,receipt_bytes=b'{"synthetic":"different"}')
        with self.assertRaisesRegex(ValueError,"actual collected artifact"):
            check(job,raw,expected,previous)

    def test_retained_observation_is_preserved_and_never_called_fresh(self):
        job,raw,expected,previous=fixture()
        job.update(cloud_observation="retained",refresh_error="Timeout")
        result=check(job,raw,expected,previous)
        self.assertEqual(result["cloud_observation"],"retained")
        self.assertEqual(result["refresh_error"],"Timeout")
        job["cloud_observation"]="unavailable"
        with self.assertRaises(ValueError):check(job,raw,expected,previous)


if __name__=="__main__":
    unittest.main()
