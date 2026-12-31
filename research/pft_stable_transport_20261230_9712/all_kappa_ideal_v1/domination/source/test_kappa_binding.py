"""Tiny binding and mock-operator controls. Real NPZ/model data are never opened."""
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
import kappa_adapter as adapter
import kappa_domination as core
import kappa_fixture as fixture
import kappa_runtime as runtime
import run_kappa_operator as operator
import uniform_exact as exact
import uniform_io as io

SOURCE=Path(__file__).parent
AUDITS=[];MOCK_OPERATORS=[]


def audit_case(request,pins,*,private=None):
    trace={};private={} if private is None else private
    try:
        with patch.object(io,"PINS",pins):adapter.audit(request,trace=trace,private_output=private)
        return trace,private
    finally:
        AUDITS.append(trace)


def write_json(path,value):
    path.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n")


def freeze_copy(root):
    root.mkdir()
    for name in runtime.EXECUTING:(root/name).write_bytes((SOURCE/name).read_bytes())
    request=root/"request.json";write_json(request,{"synthetic_mock":True})
    freeze={"schema":"hepta.kappa-domination.freeze.v1","profile":runtime.PROFILE,
        "upstream_source_freezes":runtime.UPSTREAM_SHAS,"qualification":{"passed":True},
        "request":runtime.identity(request)[1],"files":[dict(path=n,**runtime.identity(root/n)[1]) for n in sorted(runtime.EXECUTING)]}
    path=root/"freeze.json";write_json(path,freeze)
    return SimpleNamespace(request=request,freeze=path,freeze_sha256=runtime.identity(path)[1]["sha256"],out=root/"out")


class FakeChild:
    def __init__(self,timeout=False):self.timeout=timeout;self.kills=0;self.waits=0;self.done=False
    def wait(self,timeout=None):
        self.waits+=1
        if self.timeout and self.waits==1:raise subprocess.TimeoutExpired("synthetic",180)
        self.done=True
        return -9 if self.timeout else 0
    def poll(self):return 0 if self.done else None
    def kill(self):self.kills+=1


def mock_public(args,*,missing_member=False,bad_flag=False):
    out=args.out/"audit";out.mkdir()
    witness=out/"KAPPA_DOMINATION_WITNESS.private.json";write_json(witness,{"synthetic_mock_only":True})
    ledger=[{"role":role,"attempted":True,"np_load_invoked":True,"np_load_returned":True,
        "members_completed":sorted(names),"completed":True,"used_identities_qualified":True}
        for role,names in operator.MEMBERS.items()]
    if missing_member:ledger[1]["members_completed"].remove("v")
    audit={"status":"completed","completed":True,"post_binding_completed":True,"used_arrays_unchanged":True,
        "domination_trace":{"completed":True},"output":{"gvv_zero_energy_independent":False,
            "all_energy_lines_dominated":None if bad_flag else False,
            "scope":{"full_positive_domain_covered":True},"minimal_selector_is_joint_optimal_on_domain":False},
        "npz_load_ledger":ledger,"old_ideal_lower_transferred_to_all_feasible_kappa":False,
        "all_kappa_ideal_lower":None,"old_selector_ideal_lower":{"numerator_hex":"0x1","denominator_hex":"0x1"},
        "work":{"domination_calls_attempted":1,"domination_calls_completed":1}}
    audit.update(dict.fromkeys(("input_archive_reads","candidate_npz_reads","candidate_constructions",
                               "optimizer_calls","model_forwards","packet_decodes"),0))
    result={"schema":"hepta.kappa-domination.public-result.v1","status":"domination_violated",
        "freeze_sha256":args.freeze_sha256,"request_sha256":runtime.identity(args.request)[1]["sha256"],
        "source_request_bindings_unchanged":True,"audit_calls_attempted":1,"audit_calls_completed":1,
        "file_audit":audit,"private_witness":runtime.identity(witness)[1]}
    write_json(out/"KAPPA_DOMINATION_PUBLIC_RESULTS.json",result)


class BindingControls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="kappa-binding-synthetic-",dir="/dev/shm")
        self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()

    def test_01_two_archives_seven_members_holds_and_independent(self):
        for kind in ("holds","zero_v"):
            folder=self.root/kind;folder.mkdir();request,pins=fixture.build(folder,kind=kind)
            Path(request["artifacts"]["input"]["path"]).unlink()
            original=np.load;roles=[];members=[]
            class Guard:
                def __init__(self,archive,role):self.archive=archive;self.role=role;self.files=archive.files
                def __enter__(self):return self
                def __exit__(self,*args):self.archive.close()
                def __getitem__(self,name):
                    if name not in operator.MEMBERS[self.role]:raise AssertionError("unused member decoded")
                    members.append((self.role,name));return self.archive[name]
            def guarded(*args,**kwargs):
                role=adapter.ARCHIVES[len(roles)];roles.append(role)
                return Guard(original(*args,**kwargs),role)
            with patch.object(np,"load",side_effect=guarded):result,private=audit_case(request,pins)
            self.assertEqual(roles,["analytic","coefficients"]);self.assertEqual(len(members),7)
            self.assertEqual(result["work"]["used_array_post_identity_checks"],7)
            self.assertTrue(result["completed"]);self.assertTrue(result["post_binding_completed"])
            self.assertTrue(result["old_ideal_lower_transferred_to_all_feasible_kappa"])
            self.assertEqual(exact.parse(result["all_kappa_ideal_lower"]),1)
            self.assertEqual(result["output"]["gvv_zero_energy_independent"],kind=="zero_v")
            self.assertNotIn("columns_private",result["output"])
            self.assertNotIn("energy_lines_private",result["output"])
            self.assertEqual(private["parent_id"],result["parent_id"])
            self.assertEqual(result["input_archive_reads"],0)

    def test_02_violation_is_completed_math_without_transfer(self):
        request,pins=fixture.build(self.root,kind="violates")
        result,private=audit_case(request,pins)
        self.assertTrue(result["completed"]);self.assertFalse(result["output"]["all_energy_lines_dominated"])
        self.assertFalse(result["old_ideal_lower_transferred_to_all_feasible_kappa"])
        self.assertIsNone(result["all_kappa_ideal_lower"])
        witness=private["columns"][0]["positive_violation"]
        self.assertTrue(0<exact.parse(witness["u"])<=1)
        self.assertEqual(exact.parse(witness["strict_energy_improvement"]),1)
        self.assertEqual(result["optimizer_calls"],0)

    def test_03_provenance_rejection_before_npz_and_wrong_gram_after_two(self):
        for name in ("bad_provenance","wrong_gram"):
            folder=self.root/name;folder.mkdir();request,pins=fixture.build(folder,**{name:True})
            with self.assertRaises(ValueError):audit_case(request,pins)
            trace=AUDITS[-1]
            self.assertEqual(len(trace["npz_load_ledger"]),2 if name=="wrong_gram" else 0)
            self.assertEqual(trace["work"]["domination_calls_attempted"],0)
            self.assertFalse(trace["completed"])
            if name=="wrong_gram":self.assertGreater(trace["exact_geometry_trace"]["work"]["integer_products_completed"],0)

    def test_04_w_bits_gate_and_roster_gate(self):
        for name in ("wrong_w","extra_npz"):
            folder=self.root/name;folder.mkdir();request,pins=fixture.build(folder,**{name:True})
            with self.assertRaises(ValueError):audit_case(request,pins)
            trace=AUDITS[-1];self.assertEqual(trace["work"]["domination_calls_attempted"],0)
            if name=="extra_npz":self.assertFalse(trace["npz_load_ledger"][0]["np_load_invoked"])
            else:self.assertEqual(sum(len(x["members_completed"]) for x in trace["npz_load_ledger"]),7)

    def test_05_nonfinite_and_geometry_cap_keep_partial_counts(self):
        folder=self.root/"nonfinite";folder.mkdir();request,pins=fixture.build(folder,nonfinite=True)
        with self.assertRaises(ValueError):audit_case(request,pins)
        trace=AUDITS[-1]
        self.assertEqual(trace["npz_load_ledger"][1]["members_completed"],["a0","a1","v"])
        self.assertFalse(trace["npz_load_ledger"][1]["used_identities_qualified"])
        folder=self.root/"cap";folder.mkdir();request,pins=fixture.build(folder)
        with patch.object(exact,"MAX_BITS",128),self.assertRaises(ValueError):audit_case(request,pins)
        self.assertEqual(AUDITS[-1]["exact_geometry_trace"]["work"]["entries_attempted"],1)
        self.assertEqual(AUDITS[-1]["work"]["domination_calls_attempted"],0)

    def test_06_post_file_mutation_invalidates_completed_math(self):
        request,pins=fixture.build(self.root);original=core.audit_domination
        def mutate(*args,**kwargs):
            result=original(*args,**kwargs)
            with Path(request["artifacts"]["coefficients"]["path"]).open("ab") as f:f.write(b"x")
            return result
        with patch.object(core,"audit_domination",side_effect=mutate),self.assertRaises(ValueError):audit_case(request,pins)
        trace=AUDITS[-1]
        self.assertEqual(trace["work"]["domination_calls_completed"],1)
        self.assertFalse(trace["completed"]);self.assertFalse(trace["old_ideal_lower_transferred_to_all_feasible_kappa"])
        self.assertIsNone(trace["all_kappa_ideal_lower"])

    def test_07_production_source_pins_reject_synthetic_before_arrays(self):
        request,_=fixture.build(self.root)
        with self.assertRaises(ValueError):audit_case(request,dict(io.PINS))
        self.assertEqual(AUDITS[-1]["npz_load_ledger"],[])

    def test_08_freeze_helper_pins_and_request_identity(self):
        args=freeze_copy(self.root/"source")
        runtime.freeze_gate(args.request.parent,args.freeze,args.freeze_sha256,args.request)
        args.request.write_bytes(args.request.read_bytes()+b" ")
        with self.assertRaises(ValueError):runtime.freeze_gate(args.request.parent,args.freeze,args.freeze_sha256,args.request)
        frozen=json.loads(args.freeze.read_text());frozen["request"]=runtime.identity(args.request)[1]
        helper=args.request.parent/"uniform_exact.py";helper.write_bytes(helper.read_bytes()+b"\n")
        for row in frozen["files"]:
            if row["path"]==helper.name:row.update(runtime.identity(helper)[1])
        write_json(args.freeze,frozen)
        with self.assertRaises(ValueError):runtime.freeze_gate(args.request.parent,args.freeze,runtime.identity(args.freeze)[1]["sha256"],args.request)

    def run_mock(self,root,**flags):
        args=freeze_copy(root);child=FakeChild(timeout=flags.get("timeout",False))
        def factory(*a,**kw):
            if not flags.get("timeout"):mock_public(args,**flags)
            return child
        with patch.object(operator,"__file__",str(root/"run_kappa_operator.py")), \
                patch.object(subprocess,"Popen",side_effect=factory) as popen,redirect_stdout(text_io.StringIO()):
            good=operator.main(args)
        receipt=json.loads((args.out/"KAPPA_DOMINATION_OPERATOR_RECEIPT.json").read_text())
        MOCK_OPERATORS.append(receipt)
        return good,receipt,child,popen.call_count

    def test_09_mock_operator_accepts_completed_violation(self):
        good,receipt,child,calls=self.run_mock(self.root/"valid")
        self.assertTrue(good);self.assertTrue(receipt["child_result_bound_complete"])
        self.assertEqual(receipt["child_result_status"],"domination_violated")
        self.assertEqual(calls,1);self.assertEqual(child.waits,1)

    def test_10_mock_operator_rejects_incomplete_decode_and_invalid_boolean(self):
        for key in ("missing_member","bad_flag"):
            good,receipt,_,calls=self.run_mock(self.root/key,**{key:True})
            self.assertFalse(good);self.assertFalse(receipt["child_result_bound_complete"]);self.assertEqual(calls,1)

    def test_11_mock_timeout_has_no_retry(self):
        good,receipt,child,calls=self.run_mock(self.root/"timeout",timeout=True)
        self.assertFalse(good);self.assertTrue(receipt["timed_out"])
        self.assertEqual(calls,1);self.assertEqual(child.kills,1);self.assertEqual(child.waits,2)
        self.assertTrue(receipt["partial_child_work_unknown"])


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--out",required=True);args=parser.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(BindingControls))
    report={"schema":"hepta.kappa-domination.binding-controls.v1","passed":result.wasSuccessful(),
        "tests_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
        "adapter_calls":len(AUDITS),"adapter_traces":AUDITS,
        "mock_operator_calls":len(MOCK_OPERATORS),"mock_operator_receipts":MOCK_OPERATORS,
        "actual_npz_loads":0,"actual_candidates":0,"model_forwards":0,"actual_optimizations":0,
        "fixture_source_pins_patched_only_in_memory":True,"production_source_bytes_modified":False}
    Path(args.out).write_text(json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
    return 0 if result.wasSuccessful() else 1


if __name__=="__main__":raise SystemExit(main())
