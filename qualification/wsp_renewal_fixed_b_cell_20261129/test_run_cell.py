"""Synthetic wiring controls: no original graph, model, head or optimizer."""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import resource
import sys
import tempfile
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
import cell_admission
import cell_profile
import run_cell as driver


def exercise(root, last_preflight_failure=False, unknown_child=False):
    data=root/"data";data.mkdir()
    names=["ORIGINAL_PROTOCOL.json","bank/RESULT.json","numeric/mxcsr.so"]+[
        "fixture/"+str(i) for i in range(175)]
    members=[]
    for name in names:
        p=data/name;p.parent.mkdir(parents=True,exist_ok=True)
        raw=json.dumps(dict(fit_ids=[11,23,37,53,71]) if name=="ORIGINAL_PROTOCOL.json" else {}).encode()
        p.write_bytes(raw);members.append(dict(path=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    manifest=json.dumps(dict(files=members)).encode();(root/"INPUT_MEMBERS.json").write_bytes(manifest)
    protocol=dict(status="FROZEN_FOR_ONE_STUDY",transport={},execution_profile={"synthetic":True},local_sources={},
        fits=[11,23,37,53,71],mxcsr_sha256="synthetic",
        input_members_sha256=hashlib.sha256(manifest).hexdigest())
    encoded=json.dumps(protocol).encode();(root/"DRIVER_PROTOCOL.json").write_bytes(encoded)
    events=[]
    def preflight(fit,inputs,original,bank,targets,protocol,modules,work,budget):
        events.append(("preflight",fit));budget()
        n=31 if fit==71 and last_preflight_failure else 32
        for key in ("full_six_score_bit_parity_passes","fixed_b_exact_DPs_completed"):
            work[key]=work.get(key,0)+n
        if n!=32:raise ValueError("synthetic final score mismatch159")
        return {},[],dict(fit=fit,full_six_score_bit_parity=True,
            exact_optimal_policy_rebuilt=True,records=[{}]*32)
    def launch(directory,task,work,mode):
        events.append(("child",directory.name));directory.mkdir()
        return dict(state="UNKNOWN" if unknown_child else "FAILED",attempt_started=True,
            child_reaped=not unknown_child,cleanup_certain=not unknown_child,
            scientific_result_qualified=False)
    modules=dict(cell_admission=cell_admission,cell_io=NS(sync=lambda path:None),
        cell_profile=NS(verify=lambda *args:{},work_observation=cell_profile.work_observation),
        data_contract=NS(read=lambda path:json.loads(Path(path).read_bytes())),
        cell_data=NS(preflight_parent=preflight),study_io=NS(),exact_dag_certificate=NS(),
        value_graph=NS(WORK=dict(hidden_forward_calls=0)),cell_parent=NS(),
        cell_process=NS(append=lambda *args:None,launch_owned=launch))
    authority=NS(__file__=str(root/"cell_authority.py"),verify_origin=lambda x:None,
        process_cpu=lambda:.1,authenticate=lambda *args:{},import_verified=lambda x:modules,
        numeric_profile=lambda *args:({"synthetic":True},lambda:None),
        verify_input_objects=lambda *args:[],inside=lambda base,rel:Path(base)/rel,
        read_pin=lambda path,sha,size=None:driver.raw_pin(path,sha),same_runtime=lambda a,b:a==b)
    origin=dict(monotonic=time.monotonic(),pid=1,cpu_before_download=0)
    staging=json.dumps(dict(origin=origin,work=dict(object_reads=6,member_writes=178))).encode()
    (root/"STAGING.fixture.json").write_bytes(staging)
    staging_pin=dict(path=str(root/"STAGING.fixture.json"),bytes=len(staging),
        sha256=hashlib.sha256(staging).hexdigest())
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules));sys.modules.pop("cell_authority",None)
        stack.enter_context(patch.object(sys,"path",sys.path.copy()))
        stack.enter_context(patch.object(driver,"ROOT",root))
        stack.enter_context(patch.object(driver.importlib.util,"find_spec",return_value=NS(origin=str(root/"cell_authority.py"))))
        stack.enter_context(patch.object(driver.importlib,"import_module",return_value=authority))
        stack.enter_context(patch.object(driver.resource,"getrlimit",side_effect=lambda key:
            (32<<20,32<<20) if key==resource.RLIMIT_FSIZE else (-1,-1)))
        stack.enter_context(patch.object(driver.resource,"setrlimit"))
        result=driver.main(dict(output=str(root/"output"),data=str(data),objects=str(root),
            pinned=str(root),profile_receipt=str(root/"synthetic-profile"),staging_receipt=staging_pin,job_index=1),origin,
            hashlib.sha256(encoded).hexdigest())
    return result,events,json.loads((root/"output"/"JOB_RECEIPT.json").read_bytes())


class DriverTests(unittest.TestCase):
    def test_last_of160_failure_prevents_every_child(self):
        with tempfile.TemporaryDirectory() as root:
            result,events,receipt=exercise(Path(root),last_preflight_failure=True)
            self.assertEqual([kind for kind,_ in events],["preflight"]*5)
            self.assertFalse(receipt["preflight_qualified"])
            self.assertNotEqual(result["completion"],"NORMAL_COMPLETION")

    def test_full160_barrier_precedes_first_child_and_failures_are_not_retried(self):
        with tempfile.TemporaryDirectory() as root:
            result,events,receipt=exercise(Path(root))
            self.assertEqual([kind for kind,_ in events],["preflight"]*5+["child"]*5)
            self.assertTrue(receipt["preflight_qualified"])
            self.assertEqual(result["completion"],"NORMAL_COMPLETION")

    def test_failed_source_closure_does_not_import_archive_for_error_reporting(self):
        with tempfile.TemporaryDirectory() as root:
            result=dict(completion="FAILED_OR_UNKNOWN",receipt={},ledger={},
                _verified_archive=None,_verified_cpu_total=lambda:0.)
            with patch.object(driver,"main",return_value=result), \
                    patch.object(driver.importlib,"import_module") as import_module:
                with self.assertRaises(RuntimeError):
                    driver.execute(dict(artifacts=root),{}, "0"*64)
                import_module.assert_not_called()
            self.assertFalse(json.loads((Path(root)/"SUMMARY.json").read_bytes())["source_closure_qualified"])

    def test_uncertain_first_child_stops_all_remaining_parents(self):
        with tempfile.TemporaryDirectory() as root:
            result,events,receipt=exercise(Path(root),unknown_child=True)
            self.assertEqual([kind for kind,_ in events],["preflight"]*5+["child"])
            self.assertNotEqual(result["completion"],"NORMAL_COMPLETION")
            ledger=json.loads((Path(root)/"output"/"ATTEMPT_LEDGER.json").read_bytes())
            self.assertEqual(ledger["parents"][0]["state"],"UNKNOWN")
            self.assertTrue(all(not row["attempt_started"] for row in ledger["parents"][1:]))


if __name__=="__main__":unittest.main()
