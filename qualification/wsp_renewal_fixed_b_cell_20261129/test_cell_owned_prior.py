"""Original owned-terminal consistency with complete public synthetic artifacts."""
import copy
import hashlib
import io
import json
import unittest
import zipfile
from cell_owned_prior import ARTIFACTS,FIELDS,bind_owned,expected_launch


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def fixture():
    previous=dict(receipt_bytes=b'{"synthetic":"receipt"}',ledger_bytes=b'{"synthetic":"ledger"}')
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w") as archive:
        archive.writestr("JOB_RECEIPT.json",previous["receipt_bytes"])
        archive.writestr("ATTEMPT_LEDGER.json",previous["ledger_bytes"])
    zipped=output.getvalue()
    summary=json.dumps(dict(scientific_completion="NORMAL_COMPLETION",
        qualified_before_summary_write=True,cleanup_qualified=True,packaging_error=None)).encode()
    expected={key:str(i)*64 for i,key in enumerate(FIELDS,1)}
    expected.update(limits=dict(synthetic=1),boot_id_sha256=hashlib.sha256(b"fixture-boot").hexdigest())
    launch=dict({k:expected[k] for k in FIELDS},schema="hepta-fixed-b-owned-launch-v1",
        job_index=1,boot_id="fixture-boot",limits=expected["limits"])
    raw=json.dumps(launch).encode()
    final=dict(schema="hepta-fixed-b-owned-final-v1",launch_sha256=pin(raw)["sha256"],
        request_sha256=expected["request_sha256"],job_index=1,terminal="SUCCEEDED",
        child_exit_code=0,child_signal=None,child_reaped=True,cleanup_certain=True,
        process_group_terminated=True,scientific_cost_complete=True,
        scientific_cpu_seconds=1.,scientific_wall_seconds=2.,
        scientific_artifacts={name:pin(value) for name,value in zip(ARTIFACTS,
            (zipped,summary,previous["receipt_bytes"],previous["ledger_bytes"]))})
    return raw,final,zipped,summary,expected,previous


def check(case):
    launch,final,archive,summary,expected,previous=case
    raw=json.dumps(final).encode()
    return bind_owned(launch,pin(launch)["sha256"],raw,pin(raw)["sha256"],
        archive,summary,expected,previous)


class OwnedPriorTests(unittest.TestCase):
    def test_real_byte_bindings_and_external_costs_are_required(self):
        case=fixture()
        self.assertEqual(check(case)["kind"],"rog_owned_cpu")
        for key,value in (("child_exit_code",True),("cleanup_certain",False),("scientific_cost_complete",False),
                ("scientific_cpu_seconds",480.01),("scientific_wall_seconds",541.)):
            bad=copy.deepcopy(case);bad[1][key]=value
            with self.assertRaises(ValueError):check(bad)

    def test_scientific_entry_identity_is_distinct_from_driver_identity(self):
        protocol=dict(local_sources={"_entry":dict(sha256="8"*64)},execution_profile=dict(
            profile_sha256="a"*64,launcher_source_sha256="b"*64,
            entry_source_sha256="d"*64,limits={}))
        expected=expected_launch(protocol,"f"*64,dict(boot_id_sha256="c"*64),"e"*64)
        self.assertEqual(expected["entry_source_sha256"],"d"*64)
        self.assertNotEqual(expected["entry_source_sha256"],protocol["local_sources"]["_entry"]["sha256"])
        self.assertEqual(expected["study_protocol_sha256"],"f"*64)

    def test_metadata_cannot_replace_the_collected_zip_bytes(self):
        bad=list(fixture());bad[2]=bad[2]+b"changed"
        with self.assertRaises(ValueError):check(bad)

    def test_snapshot_failure_cannot_be_overruled_by_success_label(self):
        bad=list(fixture())
        bad[3]=json.dumps(dict(scientific_completion="NORMAL_COMPLETION",
            qualified_before_summary_write=False,cleanup_qualified=True,packaging_error=None)).encode()
        bad[1]["scientific_artifacts"]["SUMMARY.json"]=pin(bad[3])
        with self.assertRaises(ValueError):check(bad)


if __name__=="__main__":unittest.main()
