"""Manufactured provider receipts; do not authenticate or contact any provider."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
import cloud_collection as C


def fixture(root):
    code=dict(bytes=100,sha256="1"*64);job=dict(code=code,fit=11,domain="IID")
    request="manufactured-four-code-0";key="hc-"+C.pin(request.encode())["sha256"][:40]
    intent=dict(source_sha256=code["sha256"],requested_provider="colab",requested_account="manufactured",
        accelerator="cpu",timeout=600,colab_resource_profile=C.PROFILE["name"],artifacts=sorted(C.NAMES))
    identity=dict(job_id="manufactured-job",payload_sha256="2"*64,code_sha256=code["sha256"],
        endpoint="manufactured-endpoint",kernel_id="manufactured-kernel",session_id="manufactured-session")
    receipts=dict(allocate=dict(key=key,owned_runtime=True,runtime_submit_attempts=1,phase="bound",
        resource_contract=C.PROFILE,endpoint=identity["endpoint"]),bind=dict(resource_contract=C.PROFILE,
        bound_resource_contract_sha256=C.PROFILE["sha256"],phase="bound"),submit_local=identity,
        observation=dict(identity,state="succeeded",cloud_execution_stopped=True,submit_attempts=1),
        release=dict(phase="released"))
    files=[];manifest={}
    for name in C.NAMES:
        path=root/"artifacts"/name;path.parent.mkdir(parents=True,exist_ok=True)
        data=b"manufactured-frame" if name.endswith(".frames") else b""
        path.write_bytes(data);item=dict(name=name,path=str(path),**C.pin(data));files.append(item)
        manifest[name]=dict(size=item["bytes"],sha256=item["sha256"])
    body=dict(schema="hepta-upper-cloud-body-result-v1",body_completed=True,complete_worlds=512,
        fit=11,domain="IID",cpu_prefix_seconds=.1,wall_prefix_seconds=.2)
    tail=dict(bootstrap_exit_observed=True,error=None,cpu_seconds=.2,wall_seconds=.3)
    logs={}
    for name,value in (("stdout",body),("stderr",tail)):
        path=root/"logs"/(name+".log");path.parent.mkdir(exist_ok=True)
        # The actual bootstrap starts its record with this field, without sort_keys.
        raw=(json.dumps(value,separators=(",",":"))+"\n").encode();path.write_bytes(raw)
        logs[name]=dict(path=str(path),complete=True,**C.pin(raw))
    record=dict(schema="hepta-compute-job-v1",router_version="0.1.2",request_id=request,provider="colab",
        state="COLLECTED",account="manufactured",account_identity_sha256="3"*64,provider_request_id=key,
        provision_key=key,digest=C.pin(C.canonical(intent))["sha256"],intent=intent,
        outcome=dict(compute_succeeded=True,provider_terminal_state="succeeded"),receipts=receipts,
        effects={k:dict(status="unknown" if k=="run" else "confirmed") for k in ("allocate","bind","submit_local","run","release")},
        adapter_job_id=identity["job_id"],artifact_manifest=manifest,
        outputs=dict(directory=str(root),files=files,logs=logs,missing_expected_artifacts=[]))
    raw=C.canonical(dict(ok=True,result=record))
    expected=dict(receipt=C.pin(raw),router_source_sha256=C.ROUTER_SHA,request_id=request,
        account="manufactured",account_identity_sha256="3"*64)
    return raw,expected,job,record


class CollectionControls(unittest.TestCase):
    def test_all32_actual_files_logs_and_original_unknown_run_ack(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw,expected,job,_=fixture(root);work={};seen=[]
            result=C.collect_local(root,raw,expected,job,lambda n,b:seen.append((n,C.pin(b))),work)
            self.assertEqual(len(seen),32);self.assertEqual(work["retained_file_reads_completed"],34)
            self.assertEqual(result["historical_run_response_status"],"unknown")
            self.assertTrue(result["local_consistency_complete"])
            self.assertFalse(result["original_provider_authenticity_checked_here"])

    def test_wrong_original_source_account_or_terminal_before_file_callback(self):
        for field in ("code","account","terminal","incomplete"):
            with self.subTest(field=field),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);raw,expected,job,r=fixture(root);seen=[]
                if field=="code":job["code"]["sha256"]="4"*64
                if field=="account":expected["account"]="different"
                if field=="terminal":r["receipts"]["observation"]["cloud_execution_stopped"]=False
                if field=="incomplete":r["outputs"]["files"].pop()
                raw=C.canonical(dict(ok=True,result=r));expected["receipt"]=C.pin(raw)
                with self.assertRaises(ValueError):C.collect_local(root,raw,expected,job,lambda *x:seen.append(x),{})
                self.assertEqual(seen,[])

    def test_actual_file_tamper_keeps_prefix_and_never_marks_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw,expected,job,_=fixture(root);work={};seen=[]
            (root/"artifacts"/C.NAMES[1]).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                C.collect_local(root,raw,expected,job,lambda n,b:seen.append(n),work)
            self.assertEqual(seen,list(C.NAMES[29:])+[C.NAMES[0]])
            self.assertNotIn("complete_collections_verified",work)

    def test_failed_cost_tail_and_callback_budget_preserve_completed_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw,expected,job,r=fixture(root);tail=root/"logs/stderr.log"
            data=json.dumps(dict(bootstrap_exit_observed=True,error=None,cpu_seconds=481,wall_seconds=1),
                separators=(",",":")).encode()+b"\n";tail.write_bytes(data)
            r["outputs"]["logs"]["stderr"].update(C.pin(data))
            raw=C.canonical(dict(ok=True,result=r));expected["receipt"]=C.pin(raw);work={}
            with self.assertRaises(ValueError):C.collect_local(root,raw,expected,job,lambda *x:None,work)
            self.assertEqual(work["retained_file_reads_completed"],34)
            self.assertNotIn("complete_collections_verified",work)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw,expected,job,_=fixture(root);work={}
            def stop(*_):raise TimeoutError("manufactured post-read consumer budget")
            with self.assertRaises(TimeoutError):C.collect_local(root,raw,expected,job,stop,work)
            self.assertEqual(work["retained_file_reads_completed"],1)
            self.assertEqual(work["retained_callbacks_attempted"],1)
            self.assertNotIn("complete_collections_verified",work)
