"""Four new local direct-route controls; every provider receipt is manufactured."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import cloud_collection as C
import direct_collection as D
from test_cloud_collection import fixture as make_files


def fixture(root):
    _,_,job,router=make_files(root);job["header"]=dict(resource_admission_sha256="a"*64)
    identity=dict(job_id="job",payload_sha256="b"*64,endpoint="endpoint",kernel_id="kernel",session_id="client")
    spec=dict(variant="DEFAULT",accelerator="NONE",shape="STANDARD")
    create=dict(key="provision",account_email="fixture@example.invalid",owned_runtime=True,
        runtime_submit_attempts=1,kernel_submit_attempts=0,phase="runtime_ready",endpoint="endpoint",
        resource_contract=C.PROFILE,requested_spec=spec,actual_spec=spec)
    bind=dict(create,phase="bound",owned_kernel=True,kernel_submit_attempts=1,
        profile_hash="c"*64,kernel_id="kernel",client_session_id="client",jobs_state_dir="/manufactured/jobs",
        jobs_ledger_initialized_before_kernel=True,bound_resource_contract_sha256=C.PROFILE["sha256"])
    release=dict(bind,phase="released",release_submit_attempts=1)
    cloud=dict(identity,state="succeeded",exit_code=0,cloud_execution_stopped=True,
        cloud_process_group_alive=False,artifact_manifest_size=999,artifact_manifest_sha256="d"*64)
    status=dict(identity,state="succeeded",submit_attempts=1,code_sha256=job["code"]["sha256"],
        remote_dir="/manufactured/remote/job",cloud_execution_stopped=True,cloud_receipt=cloud,
        cloud_observation="retained",refresh_error="OriginalReadTimeout",artifacts={})
    inspected=dict(idempotency_key="submission",profile_hash=bind["profile_hash"],endpoint="endpoint",
        kernel_id="kernel",session_id="client",found=True,ledger_present=True,job=status,
        request=dict(code_sha256=job["code"]["sha256"],runner_sha256=D.SOURCE["remote_runner.py"],
            runner_matches_current=True,wall_seconds=600,artifacts=sorted(C.NAMES)))
    fetches={}
    for name in C.NAMES+("stdout","stderr"):
        if name in C.NAMES:
            item=next(x for x in router["outputs"]["files"] if x["name"]==name)
        else:item=router["outputs"]["logs"][name]
        suffix="/"+name+".bin" if name in ("stdout","stderr") else "/work/"+name
        status["artifacts"][name]=dict(size=item["bytes"],sha256=item["sha256"],remote_path=status["remote_dir"]+suffix)
        fetches[name]=dict(job_id="job",artifact=name,path=item["path"],size=item["bytes"],
            sha256=item["sha256"],verified=True,source="retained_verified_artifact")
    objects=dict(create=create,bind=bind,release=release,inspect_key=inspected,status=status,fetches=fetches)
    originals={k:C.canonical(v) for k,v in objects.items() if k!="fetches"}
    originals["fetches"]={k:C.canonical(v) for k,v in fetches.items()}
    expected=dict(source_sha256=D.SOURCE,resource_admission_sha256="a"*64,provision_key="provision",
        submission_key="submission",account_email_sha256=hashlib.sha256(create["account_email"].encode()).hexdigest())
    repin(originals,expected)
    return originals,expected,job,objects


def repin(raw,expected):
    expected["receipts"]={k:C.pin(v) for k,v in raw.items() if k!="fetches"}
    expected["fetches"]={k:C.pin(v) for k,v in raw["fetches"].items()}


class DirectControls(unittest.TestCase):
    def test_original_direct_lifecycle_all34_whole_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw,expected,job,_=fixture(root);work={};seen=[]
            out=D.collect_local(root,raw,expected,job,lambda n,b:seen.append(n),work)
            self.assertEqual(len(seen),32);self.assertEqual(work["retained_file_reads_completed"],34)
            self.assertFalse(out["router_executed"]);self.assertFalse(out["original_provider_authenticity_checked_here"])
            self.assertEqual(out["refresh_error"],"OriginalReadTimeout")

    def test_external_runtime_changed_profile_or_unstopped_job_before_files(self):
        for which in ("owned","spec","profile","stopped","attempt"):
            with self.subTest(which=which),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);raw,expected,job,objects=fixture(root);seen=[]
                if which=="owned":objects["create"]["owned_runtime"]=False
                if which=="spec":objects["create"]["actual_spec"]=dict(variant="GPU",accelerator="T4",shape="STANDARD")
                if which=="profile":objects["bind"]["profile_hash"]="9"*64
                if which=="stopped":objects["status"]["cloud_receipt"]["cloud_process_group_alive"]=True
                if which=="attempt":objects["status"]["submit_attempts"]=True
                for k in ("create","bind","status"):raw[k]=C.canonical(objects[k])
                repin(raw,expected)
                with self.assertRaises(ValueError):D.collect_local(root,raw,expected,job,lambda *x:seen.append(x),{})
                self.assertEqual(seen,[])

    def test_incomplete_fetches_and_actual_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw,expected,job,_=fixture(root);raw["fetches"].pop("stdout");repin(raw,expected)
            with self.assertRaises(ValueError):D.bind(raw,expected,job,{})
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw,expected,job,_=fixture(root);work={};seen=[]
            (root/"artifacts"/C.NAMES[1]).write_bytes(b"changed")
            with self.assertRaises(ValueError):D.collect_local(root,raw,expected,job,lambda n,b:seen.append(n),work)
            self.assertEqual(seen,list(C.NAMES[29:])+[C.NAMES[0]])
            self.assertNotIn("complete_direct_collections_verified",work)

    def test_overspent_bootstrap_and_consumer_failure_keep_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw,expected,job,objects=fixture(root);work={}
            f=objects["fetches"]["stderr"];path=Path(f["path"])
            data=json.dumps(dict(bootstrap_exit_observed=True,error=None,cpu_seconds=481.,wall_seconds=1.),
                separators=(",",":")).encode()+b"\n";path.write_bytes(data)
            f.update(size=len(data),sha256=C.pin(data)["sha256"])
            objects["status"]["artifacts"]["stderr"].update(size=f["size"],sha256=f["sha256"])
            raw["fetches"]["stderr"]=C.canonical(f);raw["status"]=C.canonical(objects["status"]);repin(raw,expected)
            with self.assertRaises(ValueError):D.collect_local(root,raw,expected,job,lambda *x:None,work)
            self.assertEqual(work["retained_file_reads_completed"],34)
            self.assertNotIn("complete_direct_collections_verified",work)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw,expected,job,_=fixture(root);work={}
            def fail(*_):raise TimeoutError("postcollection budget")
            with self.assertRaises(TimeoutError):D.collect_local(root,raw,expected,job,fail,work)
            self.assertEqual(work["retained_file_reads_completed"],1)
            self.assertNotIn("complete_direct_collections_verified",work)


if __name__=="__main__":unittest.main()
