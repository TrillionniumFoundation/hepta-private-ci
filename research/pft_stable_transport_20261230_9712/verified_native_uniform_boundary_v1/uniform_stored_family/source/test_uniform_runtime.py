"""Freeze, resource and mock-CLI controls; no actual child or model archives."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import uniform_adapter as loader
import uniform_io as bound_io
import run_uniform_audit as audit
import run_uniform_operator as operator
import uniform_runtime as runtime

SOURCE=Path(__file__).parent


def write_json(path,value):
    path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")


def make_freeze(root):
    root.mkdir()
    for name in runtime.EXECUTING: (root/name).write_bytes((SOURCE/name).read_bytes())
    request=root/"request.private.json"; write_json(request,{"synthetic_mock_no_arrays":True})
    value={"schema":"hepta.uniform-storage.freeze.v1","profile":dict(runtime.PROFILE),
        "upstream_source_freezes":runtime.UPSTREAM_SHAS,"qualification":{"passed":True},
        "request":runtime.identity(request)[1],"files":[]}
    for name in sorted(runtime.EXECUTING):
        value["files"].append(dict(path=name,**runtime.identity(root/name)[1]))
    freeze=root/"freeze.json"; write_json(freeze,value)
    return SimpleNamespace(request=request,freeze=freeze,freeze_sha256=runtime.identity(freeze)[1]["sha256"],out=root/"output")


class Child:
    def __init__(self,events): self.events=list(events); self.kills=0; self.waits=0; self.done=False
    def wait(self,timeout=None):
        self.waits+=1; value=self.events.pop(0)
        if isinstance(value,BaseException): raise value
        self.done=True
        return value
    def poll(self): return 0 if self.done else None
    def kill(self): self.kills+=1


def mock_public(args,complete=True):
    path=args.out/"audit"; path.mkdir()
    roles=list(bound_io.WANTED) if complete else list(bound_io.WANTED)[:2]
    value={"schema":"hepta.uniform-storage.public-result.v1","status":"bounded_frozen_storage_family",
        "freeze_sha256":args.freeze_sha256,"request_sha256":runtime.identity(args.request)[1]["sha256"],
        "source_request_bindings_unchanged":True,"audit_calls_attempted":1,"audit_calls_completed":1,
        "file_audit":{"completed":True,"post_binding_completed":True,
          "work":{"uniform_calls_attempted":1,"uniform_calls_completed":1},"npz_load_ledger":[
            {"role":k,"attempted":True,"np_load_invoked":True,"np_load_returned":True,
             "members_completed":sorted(bound_io.WANTED[k]),"completed":True,"used_identities_qualified":True} for k in roles]}}
    write_json(path/"UNIFORM_STORAGE_PUBLIC_RESULTS.json",value)


class RuntimeControls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="storage-gap-cli-synthetic-",dir="/dev/shm")
        self.root=Path(self.temp.name)/"source"
        self.args=make_freeze(self.root)

    def tearDown(self): self.temp.cleanup()

    def run_operator(self,factory):
        with patch.object(operator,"__file__",str(self.root/"run_uniform_operator.py")), \
                patch.object(subprocess,"Popen",side_effect=factory) as popen,redirect_stdout(io.StringIO()):
            passed=operator.main(self.args)
        result=json.loads((self.args.out/"UNIFORM_STORAGE_OPERATOR_RECEIPT.json").read_text())
        return passed,result,popen

    def test_freeze_request_and_qualification_rejection(self):
        _,_,ids=runtime.freeze_gate(self.root,self.args.freeze,self.args.freeze_sha256,self.args.request)
        self.assertEqual(set(ids["sources"]),runtime.EXECUTING)
        original=self.args.request.read_bytes(); self.args.request.write_bytes(original+b" ")
        with self.assertRaises(ValueError): runtime.freeze_gate(self.root,self.args.freeze,self.args.freeze_sha256,self.args.request)
        self.args.request.write_bytes(original)
        value=json.loads(self.args.freeze.read_text()); value["qualification"]["passed"]=False
        write_json(self.args.freeze,value)
        with self.assertRaises(ValueError):
            runtime.freeze_gate(self.root,self.args.freeze,runtime.identity(self.args.freeze)[1]["sha256"],self.args.request)

    def test_profile_boolean_is_not_an_integer_cpu_count(self):
        value=json.loads(self.args.freeze.read_text()); value["profile"]["cpus"]=True
        write_json(self.args.freeze,value)
        with self.assertRaises(ValueError):
            runtime.freeze_gate(self.root,self.args.freeze,runtime.identity(self.args.freeze)[1]["sha256"],self.args.request)

    def test_preflight_failure_has_zero_child_attempts(self):
        self.args.freeze_sha256="0"*64
        passed,result,popen=self.run_operator(lambda *a,**k:self.fail("must not launch"))
        self.assertFalse(passed); self.assertEqual(popen.call_count,0)
        self.assertEqual(result["child_start_attempted"],0)

    def test_popen_failure_counts_attempt_but_no_start_and_redacts_paths(self):
        passed,result,popen=self.run_operator(lambda *a,**k:(_ for _ in ()).throw(OSError("PRIVATE_PATH_SENTINEL")))
        self.assertFalse(passed); self.assertEqual(popen.call_count,1)
        self.assertEqual(result["child_start_attempted"],1); self.assertEqual(result["child_started"],0)
        self.assertNotIn("PRIVATE_PATH_SENTINEL",json.dumps(result))

    def test_timeout_kills_and_reaps_once_no_retry(self):
        child=Child([subprocess.TimeoutExpired("synthetic",180),-9])
        passed,result,popen=self.run_operator(lambda *a,**k:child)
        self.assertFalse(passed); self.assertEqual(popen.call_count,1)
        self.assertTrue(result["timed_out"]); self.assertEqual(result["child_reaped"],1)
        self.assertEqual(child.kills,1); self.assertEqual(child.waits,2)
        self.assertTrue(result["partial_child_work_unknown"])

    def test_interrupt_also_kills_and_reaps(self):
        child=Child([KeyboardInterrupt(),-9])
        passed,result,popen=self.run_operator(lambda *a,**k:child)
        self.assertFalse(passed); self.assertEqual(popen.call_count,1)
        self.assertEqual(result["operator_error"]["type"],"KeyboardInterrupt")
        self.assertEqual(child.kills,1); self.assertEqual(result["child_reaped"],1)

    def test_mock_success_binds_complete_result_and_fixed_launch_arguments(self):
        def factory(*args,**kwargs): mock_public(self.args); return Child([0])
        passed,result,popen=self.run_operator(factory)
        self.assertTrue(passed); self.assertEqual(result["status"],"completed")
        self.assertTrue(result["child_result_bound_complete"])
        command=popen.call_args.args[0]
        self.assertIn("-B",command); self.assertIn("--request",command)
        self.assertIs(popen.call_args.kwargs["preexec_fn"],operator.restrict)
        self.assertEqual(popen.call_args.kwargs["env"]["OPENBLAS_NUM_THREADS"],"1")

    def test_zero_exit_and_success_string_do_not_cover_missing_third_decode(self):
        def factory(*args,**kwargs): mock_public(self.args,complete=False); return Child([0])
        passed,result,_=self.run_operator(factory)
        self.assertFalse(passed); self.assertFalse(result["child_result_bound_complete"])

    def test_late_source_change_keeps_child_counts_but_rejects_success(self):
        def factory(*args,**kwargs):
            mock_public(self.args)
            p=self.root/"uniform_evidence.py"; p.write_bytes(p.read_bytes()+b"\n")
            return Child([0])
        passed,result,_=self.run_operator(factory)
        self.assertFalse(passed); self.assertEqual(result["child_reaped"],1)
        self.assertFalse(result["source_request_bindings_unchanged"])

    def test_restrict_sets_one_cpu_and_all_soft_hard_limits(self):
        with patch.object(os,"sched_getaffinity",return_value={4,5}), \
                patch.object(os,"sched_setaffinity") as affinity,patch.object(runtime.resource,"setrlimit") as limits:
            operator.restrict()
        affinity.assert_called_once_with(0,{4})
        self.assertEqual(len(limits.call_args_list),3)
        values={call.args[0]:call.args[1] for call in limits.call_args_list}
        self.assertEqual(values[runtime.resource.RLIMIT_AS],(512*1024**2,)*2)
        self.assertEqual(values[runtime.resource.RLIMIT_FSIZE],(8*1024**2,)*2)
        self.assertEqual(values[runtime.resource.RLIMIT_CPU],(180,)*2)

    def test_profile_gate_reads_real_limits_and_exact_software(self):
        values={runtime.resource.RLIMIT_AS:(512*1024**2,)*2,
                runtime.resource.RLIMIT_FSIZE:(8*1024**2,)*2,runtime.resource.RLIMIT_CPU:(180,)*2}
        env={name:"1" for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}
        with patch.object(os,"sched_getaffinity",return_value={4}),patch.dict(os.environ,env), \
                patch.object(runtime.resource,"getrlimit",side_effect=values.__getitem__), \
                patch.object(runtime.platform,"python_version",return_value="3.12.16"):
            self.assertEqual(runtime.profile_gate("2.3.5","1.17.0"),runtime.PROFILE)
            with self.assertRaises(ValueError): runtime.profile_gate("2.3.6","1.17.0")
            with patch.dict(os.environ,{"OMP_NUM_THREADS":"2"}),self.assertRaises(ValueError):
                runtime.profile_gate("2.3.5","1.17.0")

    def test_runner_failure_retains_partial_trace_and_no_private_error_message(self):
        def fail(request,*,trace):
            trace.update(npz_load_ledger=[{"alias":"input","attempted":True,"completed":False}],completed=False)
            raise ValueError("PRIVATE_PATH_SENTINEL")
        with patch.object(audit,"__file__",str(self.root/"run_uniform_audit.py")), \
                patch.object(runtime,"profile_gate",return_value=dict(runtime.PROFILE)), \
                patch.object(loader,"audit",side_effect=fail),redirect_stdout(io.StringIO()):
            self.assertFalse(audit.main(self.args))
        result=json.loads((self.args.out/"UNIFORM_STORAGE_PUBLIC_RESULTS.json").read_text())
        self.assertEqual(result["audit_calls_attempted"],1); self.assertEqual(result["audit_calls_completed"],0)
        self.assertEqual(len(result["file_audit"]["npz_load_ledger"]),1)
        self.assertTrue(result["source_request_bindings_unchanged"])
        self.assertNotIn("PRIVATE_PATH_SENTINEL",json.dumps(result))


if __name__=="__main__": unittest.main(verbosity=2)
