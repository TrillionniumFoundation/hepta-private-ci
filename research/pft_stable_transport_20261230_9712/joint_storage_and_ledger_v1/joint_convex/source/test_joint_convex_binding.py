"""New-core integration and robust operator controls on tiny synthetic material."""
import argparse
from contextlib import redirect_stdout
import io as text_io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import joint_convex_adapter as adapter
import joint_convex_runtime as runtime
import run_joint_convex_operator as operator
import kappa_fixture as fixture
import uniform_io as io
import uniform_exact as exact

SOURCE=Path(__file__).parent;AUDITS=[];OPERATORS=[]


def build(root,**kwargs):
    request,pins=fixture.build(root,**kwargs)
    request["schema"]="hepta.joint-convex-readonly.request.v1"
    return request,pins


def run_audit(request,pins):
    trace={};private={}
    try:
        with patch.object(io,"PINS",pins):adapter.audit(request,trace=trace,private_output=private)
        return trace,private
    finally:AUDITS.append(trace)


def write(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")


def freeze_copy(root):
    root.mkdir()
    for name in runtime.EXECUTING|set(runtime.SOLVER_PROOF_PINS):
        dst=root/name;dst.parent.mkdir(exist_ok=True,parents=True);dst.write_bytes((SOURCE/name).read_bytes())
    request=root/"request.json";write(request,{"synthetic_mock_no_actual_arrays":True})
    value={"schema":"hepta.joint-convex-readonly.freeze.v1","profile":runtime.PROFILE,
        "upstream_source_freezes":runtime.UPSTREAM_SHAS,"qualification":{"passed":True},
        "request":runtime.identity(request)[1],"files":[dict(path=n,**runtime.identity(root/n)[1])
            for n in sorted(runtime.EXECUTING|set(runtime.SOLVER_PROOF_PINS))]}
    freeze=root/"freeze.json";write(freeze,value)
    return SimpleNamespace(request=request,freeze=freeze,freeze_sha256=runtime.identity(freeze)[1]["sha256"],out=root/"out")


class Child:
    def __init__(self,events):self.events=list(events);self.kills=0;self.waits=0;self.done=False
    def wait(self,timeout=None):
        self.waits+=1;value=self.events.pop(0)
        if isinstance(value,BaseException):raise value
        self.done=True;return value
    def poll(self):return 0 if self.done else None
    def kill(self):self.kills+=1


def mock_result(args,full=True):
    root=args.out/"audit";root.mkdir()
    witness=root/"JOINT_CONVEX_WITNESS.private.json";write(witness,{"synthetic_mock":True})
    lower={"numerator_hex":"0x0","denominator_hex":"0x1"}
    audit={"status":"completed","completed":True,"post_binding_completed":True,"used_arrays_unchanged":True,
        "joint_solver_trace":{"completed":True},"output":{"schema":"hepta.convex-joint-scalar.v1",
            "domain":{"full_positive_domain_covered":full},"all_feasible_kappa":True,
            "stored_weight_global_optimality":False,"global_lower":lower,"work":{"segments_completed":1}},
        "all_kappa_ideal_lower":lower,"work":{"joint_solver_calls_attempted":1,"joint_solver_calls_completed":1},
        "npz_load_ledger":[{"role":role,"attempted":True,"np_load_invoked":True,"np_load_returned":True,
            "members_completed":sorted(names),"completed":True,"used_identities_qualified":True}
            for role,names in operator.MEMBERS.items()]}
    audit.update(dict.fromkeys(("input_archive_reads","candidate_npz_reads","candidate_constructions",
        "actual_weight_training_calls","model_forwards","packet_decodes","old_scalar_reference_calls"),0))
    value={"schema":"hepta.joint-convex-readonly.public-result.v1","status":"bounded_complete_ideal_kappa_family",
        "freeze_sha256":args.freeze_sha256,"request_sha256":runtime.identity(args.request)[1]["sha256"],
        "source_request_bindings_unchanged":True,"audit_calls_attempted":1,"audit_calls_completed":1,
        "solver_qualification_freeze_sha256":runtime.SOLVER_PROOF_PINS["solver_source/QUALIFICATION_FREEZE_V1.json"],
        "solver_peer_review_identity_sha256":runtime.SOLVER_PROOF_PINS["peer_review/CONVEX_JOINT_REVIEW_IDENTITIES_V1.json"],
        "file_audit":audit,"private_witness":runtime.identity(witness)[1]}
    write(root/"JOINT_CONVEX_PUBLIC_RESULTS.json",value)


class Controls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="joint-convex-binding-synthetic-",dir="/dev/shm")
        self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()

    def test_01_expanded_family_is_actually_solved_once(self):
        for kind,minimum in (("holds",1),("violates",0),("zero_v",1)):
            root=self.root/kind;root.mkdir();request,pins=build(root,kind=kind)
            Path(request["artifacts"]["input"]["path"]).unlink()
            result,private=run_audit(request,pins)
            self.assertTrue(result["completed"]);self.assertTrue(result["post_binding_completed"])
            self.assertEqual(exact.parse(result["output"]["global_lower"]),minimum)
            self.assertEqual(exact.parse(result["output"]["global_upper"]),minimum)
            self.assertEqual(exact.parse(result["output"]["u"]),1)
            self.assertTrue(result["output"]["domain"]["full_positive_domain_covered"])
            self.assertEqual(result["work"]["joint_solver_calls_attempted"],1)
            self.assertEqual(result["work"]["joint_solver_calls_completed"],1)
            self.assertEqual(result["output"]["work"]["segments_completed"],1)
            self.assertEqual(len(result["npz_load_ledger"]),2)
            self.assertEqual(sum(len(x["members_completed"]) for x in result["npz_load_ledger"]),7)
            self.assertEqual(result["old_scalar_reference_calls"],0)
            self.assertNotIn("selected_piece",result["output"])
            self.assertIn("selected_piece",private["solver_answer"])
            self.assertEqual(result["input_archive_reads"],0)

    def test_02_wrong_gram_and_wrong_w_block_before_solver(self):
        for name in ("wrong_gram","wrong_w"):
            root=self.root/name;root.mkdir();request,pins=build(root,**{name:True})
            with self.assertRaises(ValueError):run_audit(request,pins)
            trace=AUDITS[-1]
            self.assertEqual(len(trace["npz_load_ledger"]),2)
            self.assertEqual(trace["work"]["joint_solver_calls_attempted"],0)

    def test_03_post_mutation_invalidates_success_without_second_solve(self):
        request,pins=build(self.root,kind="violates");original=adapter.core.solve
        def mutate(*args,**kwargs):
            result=original(*args,**kwargs)
            with Path(request["artifacts"]["coefficients"]["path"]).open("ab") as f:f.write(b"x")
            return result
        with patch.object(adapter.core,"solve",side_effect=mutate),self.assertRaises(ValueError):run_audit(request,pins)
        trace=AUDITS[-1]
        self.assertEqual(trace["work"]["joint_solver_calls_completed"],1)
        self.assertFalse(trace["completed"]);self.assertIsNone(trace["all_kappa_ideal_lower"])

    def test_04_root_solver_and_peer_pins_cannot_be_replaced(self):
        args=freeze_copy(self.root/"frozen")
        runtime.freeze_gate(args.request.parent,args.freeze,args.freeze_sha256,args.request)
        name="peer_review/CONVEX_JOINT_REVIEW_IDENTITIES_V1.json"
        path=args.request.parent/name;path.write_bytes(path.read_bytes()+b" ")
        freeze=json.loads(args.freeze.read_text())
        for row in freeze["files"]:
            if row["path"]==name:row.update(runtime.identity(path)[1])
        write(args.freeze,freeze)
        with self.assertRaises(ValueError):runtime.freeze_gate(args.request.parent,args.freeze,runtime.identity(args.freeze)[1]["sha256"],args.request)

    def mock_operator(self,name,kind):
        root=self.root/name;args=freeze_copy(root)
        events={"pass":[0],"narrow":[0],"timeout":[subprocess.TimeoutExpired("synthetic",180),-9],
                "interrupt":[KeyboardInterrupt(),-9],"startup":[]}[kind]
        child=Child(events)
        def factory(*a,**kw):
            if kind=="startup":raise OSError("PRIVATE_PATH_SENTINEL")
            if kind in ("pass","narrow"):mock_result(args,kind=="pass")
            return child
        with patch.object(operator,"__file__",str(root/"run_joint_convex_operator.py")), \
                patch.object(subprocess,"Popen",side_effect=factory) as popen,redirect_stdout(text_io.StringIO()):
            accepted=operator.main(args)
        receipt=json.loads((args.out/"JOINT_CONVEX_OPERATOR_RECEIPT.json").read_text())
        OPERATORS.append(receipt)
        self.assertEqual(popen.call_count,1)
        return accepted,receipt,child

    def test_05_operator_accepts_full_result_rejects_narrow_domain(self):
        good,receipt,_=self.mock_operator("valid","pass")
        self.assertTrue(good);self.assertTrue(receipt["child_result_bound_complete"])
        good,receipt,_=self.mock_operator("invalid","narrow")
        self.assertFalse(good);self.assertFalse(receipt["child_result_bound_complete"])

    def test_06_startup_failure_has_attempt_no_started_child_and_redacted_error(self):
        good,receipt,_=self.mock_operator("startup","startup")
        self.assertFalse(good);self.assertEqual(receipt["child_start_attempted"],1)
        self.assertEqual(receipt["child_started"],0);self.assertEqual(receipt["child_reaped"],0)
        self.assertNotIn("PRIVATE_PATH_SENTINEL",json.dumps(receipt))

    def test_07_timeout_and_interrupt_kill_reap_once_without_retry(self):
        for kind in ("timeout","interrupt"):
            good,receipt,child=self.mock_operator(kind,kind)
            self.assertFalse(good);self.assertEqual(child.kills,1);self.assertEqual(child.waits,2)
            self.assertEqual(receipt["child_started"],1);self.assertEqual(receipt["child_reaped"],1)
            self.assertTrue(receipt["partial_child_work_unknown"])
            if kind=="interrupt":self.assertEqual(receipt["operator_error"]["type"],"KeyboardInterrupt")


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--out",required=True);args=parser.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Controls))
    report={"schema":"hepta.joint-convex-readonly.binding-controls.v1","passed":result.wasSuccessful(),
        "tests_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
        "adapter_calls":len(AUDITS),"adapter_traces":AUDITS,"mock_operator_calls":len(OPERATORS),
        "mock_operator_receipts":OPERATORS,"actual_npz_loads":0,"actual_problem_solves":0,
        "actual_weight_candidates":0,"model_forwards":0,"fixture_source_pins_patched_only_in_memory":True}
    Path(args.out).write_text(json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
    return 0 if result.wasSuccessful() else 1


if __name__=="__main__":raise SystemExit(main())
