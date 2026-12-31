"""Tiny four-NPZ fixtures only; the real model/candidate archives are never opened."""
from contextlib import ExitStack
import copy
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import numpy as np
import bound_storage_gap as bound
import file_storage_gap as loader
from test_bound_storage_gap import fixture as bound_fixture

ORIGINAL_SOURCE=Path("/workspace/scratch/9712401570d1/interval_verify/original_source")


def write_json(path,value):
    path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")


def ref(path):
    raw=path.read_bytes()
    return {"path":str(path),"bytes":len(raw),"sha256":loader.sha_bytes(raw)}


def file_record(path,key="name"):
    value=ref(path)
    return {key:path.name,"bytes":value["bytes"],"sha256":value["sha256"]}


def tiny_fixture(root,*,wrong_head=False,extra_member=False,proxy=1,status="constructed_and_receivers_verified"):
    parent=root/"parent"; parent.mkdir()
    groups,_=bound_fixture()
    groups["original_fields"]["base_w3"][4]=1.
    groups["final_fields"]["base_w3"][4]=1.
    data={k:a.astype(np.float64) for k,a in groups["original_fields"].items()}
    data.update(head=np.array([0.,0.,0.,0.,0. if wrong_head else 1.]),
                bias=np.asarray(0.,np.float64),marker_m=np.zeros((1,1,5),np.float64))
    analytic=dict(groups["analytic"],original_selected_head=np.ones(1,np.float64),
                  targets=np.zeros((1,1),np.float64))
    coefficients=dict(groups["coefficients"],q0=np.zeros(1,np.float64),q1=np.zeros(1,np.float64))
    candidate=dict(groups["final_fields"],**groups["candidate_aux"],
                   targets=np.zeros((1,1),np.float64),left=np.zeros((5,2),np.float64),right=np.zeros((1,2),np.float64))
    arrays={"input":data,"analytic":analytic,"coefficients":coefficients,"candidate":candidate}
    paths={k:root/(k+".npz") for k in arrays}
    for role,values in arrays.items():
        saved=dict(values)
        if role=="candidate" and extra_member: saved["unexpected"]=np.zeros(1)
        np.savez_compressed(paths[role],**saved)
    im={"schema":"hepta.laya_gelu.input_binding.v1","private_artifact":file_record(paths["input"],"filename"),
        "arrays":loader.array_records(data)}
    paths["input_manifest"]=parent/"GELU_INPUT_MANIFEST.json"
    write_json(paths["input_manifest"],im)
    protocol={"schema":"hepta.joint_scale.protocol.v1","input_sha256":ref(paths["input"])["sha256"],
              "design_activation_floor":6,"body_cost_scale":1,"head_cost_scale":1}
    write_json(parent/"JOINT_SCALE_PROTOCOL.json",protocol)
    closure=("reference/one_row_construct.py","column_shift_core.py","dyadic_norms.py",
             "joint_scale.py","joint_scale_core.py")
    for name in closure:
        p=parent/name; p.parent.mkdir(exist_ok=True)
        p.write_bytes((ORIGINAL_SOURCE/name).read_bytes())
    manifest={"schema":"hepta.joint_scale.source_freeze.v1","files":[]}
    for name in sorted(closure+("GELU_INPUT_MANIFEST.json","JOINT_SCALE_PROTOCOL.json")):
        r=ref(parent/name); manifest["files"].append({"path":name,"bytes":r["bytes"],"sha256":r["sha256"]})
    source_manifest=parent/"JOINT_SCALE_SOURCE_MANIFEST.json"
    write_json(source_manifest,manifest)
    source_id=ref(source_manifest)
    am={"schema":"hepta.joint_scale.candidate_manifest.v1","input_sha256":ref(paths["input"])["sha256"],
        "protocol_sha256":ref(parent/"JOINT_SCALE_PROTOCOL.json")["sha256"],
        "source_manifest_sha256":source_id["sha256"],"analytic":file_record(paths["analytic"]),
        "analytic_arrays":loader.array_records(analytic)}
    paths["analytic_manifest"]=root/"analytic_manifest.json"; write_json(paths["analytic_manifest"],am)
    original_records=loader.array_records(groups["original_fields"])
    cm={"schema":"hepta.rank2-piecewise.candidate-manifest.v1","freeze_sha256":"0"*64,
        "parent_id":loader.sha_bytes(bound._canonical(original_records)),
        "candidate":file_record(paths["candidate"]),"coefficient_archive":file_record(paths["coefficients"]),
        "candidate_arrays":loader.array_records(candidate),"coefficient_arrays":loader.array_records(coefficients),
        "original_fields":original_records,"final_fields":loader.array_records(groups["final_fields"])}
    paths["candidate_manifest"]=root/"candidate_manifest.json"; write_json(paths["candidate_manifest"],cm)
    parents={k:ref(paths[role])["sha256"] for k,role in (("input","input"),("input_manifest","input_manifest"),
             ("analytic","analytic"),("candidate_manifest","analytic_manifest"))}
    parents.update(source_manifest=source_id["sha256"],protocol=am["protocol_sha256"])
    pub={"schema":"hepta.rank2-piecewise.construction.v1","status":status,"freeze_sha256":"0"*64,
        "new_candidates_attempted":1,"new_candidates_completed":1,"bound_bytes_unchanged":True,
        "parent_artifact_sha256":parents,"scalar":{"u_binary64":1.0,
        "binary64_u_exact_proxy_energy":{"numerator_hex":hex(proxy),"denominator_hex":"0x1"}}}
    paths["public_results"]=root/"public_results.json"; write_json(paths["public_results"],pub)
    strict={"schema":"hepta.rank2-optimized-strict.result.v1","status":"evaluated",
        "bound_bytes_unchanged":True,"unchanged_other_eight_fields":True,"original_artifact_sha256":parents,
        "new_artifact_sha256":{k:ref(paths[role])["sha256"] for k,role in (("candidate","candidate"),
          ("coefficients","coefficients"),("manifest","candidate_manifest"),("result","public_results"))}}
    strict["new_artifact_sha256"]["freeze"]="0"*64
    paths["strict_results"]=root/"strict_results.json"; write_json(paths["strict_results"],strict)
    request={"schema":"hepta.storage-gap.file-request.v1","parent_source":str(parent),
        "artifacts":{k:ref(p) for k,p in paths.items()},"dimensions":{"feature":5,"selected":1,"constraints":1}}
    return request,source_id


def fixture_pins(identity):
    stack=ExitStack()
    stack.enter_context(patch.object(loader,"PARENT_MANIFEST_SHA",identity["sha256"]))
    stack.enter_context(patch.object(loader,"PARENT_MANIFEST_BYTES",identity["bytes"]))
    return stack


class FileControls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="storage-gap-synthetic-",dir="/dev/shm")
        self.root=Path(self.temp.name)

    def tearDown(self): self.temp.cleanup()

    def test_four_decodes_exact_hand_result_scalar_3d_and_cache_restoration(self):
        request,pin=tiny_fixture(self.root)
        fake=types.ModuleType("joint_scale_core"); trace={}
        with fixture_pins(pin),patch.dict(sys.modules,{"joint_scale_core":fake}),patch.object(np,"load",wraps=np.load) as load:
            result=loader.audit_files(request,trace=trace)
            self.assertIs(sys.modules["joint_scale_core"],fake)
        self.assertIs(result,trace); self.assertEqual(load.call_count,4)
        self.assertEqual(result["status"],"completed")
        self.assertEqual([r["alias"] for r in result["npz_load_ledger"]],list(loader.ARCHIVES))
        self.assertTrue(all(r["completed"] and r["identity_qualified"] for r in result["npz_load_ledger"]))
        self.assertTrue(all(r["np_load_invoked"] and r["np_load_returned"] for r in result["npz_load_ledger"]))
        self.assertEqual(result["output"]["ten_field_update_sq"]["numerator_hex"],"0x1")
        self.assertEqual(result["output"]["audit"]["total"]["storage_gap_sq"]["numerator_hex"],"0x0")
        self.assertEqual(result["original_parent_mapping_completed"],1)
        self.assertEqual(len(result["parent_module_ledger"]),5)
        self.assertEqual(result["bound_adapter_trace"]["work"]["array_identity_completions"],56)
        self.assertTrue(result["post_binding_completed"])
        self.assertEqual(json.loads(json.dumps(trace,allow_nan=False)),trace)
        self.assertFalse(result["physical_head_recomputed_here"])

    def test_unpatched_production_pin_rejects_tiny_fixture_before_npz(self):
        request,_=tiny_fixture(self.root); trace={}
        with self.assertRaises(ValueError): loader.audit_files(request,trace=trace)
        self.assertEqual(trace["npz_load_ledger"],[])
        self.assertEqual(trace["status"],"failed")

    def test_original_public_source_gate_26_files_without_arrays(self):
        trace={"file_read_ledger":[]}
        _,qualified,_,refs=loader.parent_source_gate(ORIGINAL_SOURCE,trace)
        self.assertEqual(len(qualified),26); self.assertEqual(len(refs),27)
        self.assertEqual(qualified["joint_scale_core.py"],loader.PARENT_CORE_SHA)

    def test_incomplete_public_result_rejected_before_npz(self):
        request,pin=tiny_fixture(self.root,status="failed"); trace={}
        with fixture_pins(pin),self.assertRaises(ValueError): loader.audit_files(request,trace=trace)
        self.assertEqual(trace["npz_load_ledger"],[])
        self.assertTrue(trace["post_binding_completed"])

    def test_changed_coeff_file_retains_two_decodes_and_third_attempt(self):
        request,pin=tiny_fixture(self.root); trace={}
        p=Path(request["artifacts"]["coefficients"]["path"])
        raw=bytearray(p.read_bytes()); raw[-1]^=1; p.write_bytes(raw)
        with fixture_pins(pin),self.assertRaises(ValueError): loader.audit_files(request,trace=trace)
        rows=trace["npz_load_ledger"]
        self.assertEqual(len(rows),3)
        self.assertTrue(rows[0]["completed"] and rows[1]["completed"])
        self.assertFalse(rows[2]["completed"])
        self.assertFalse(rows[2]["np_load_invoked"])
        self.assertEqual(trace["bound_adapter_attempted"],0)

    def test_extra_zip_member_rejected_before_fourth_decode(self):
        request,pin=tiny_fixture(self.root,extra_member=True); trace={}
        with fixture_pins(pin),self.assertRaises(ValueError): loader.audit_files(request,trace=trace)
        rows=trace["npz_load_ledger"]
        self.assertEqual(len(rows),4); self.assertTrue(all(r["completed"] for r in rows[:3]))
        self.assertFalse(rows[3]["completed"]); self.assertEqual(rows[3]["members_completed"],0)
        self.assertFalse(rows[3]["np_load_invoked"])

    def test_stored_head_mapping_rejected_after_four_qualified_loads(self):
        request,pin=tiny_fixture(self.root,wrong_head=True); trace={}
        with fixture_pins(pin),self.assertRaises(ValueError): loader.audit_files(request,trace=trace)
        self.assertTrue(all(r["identity_qualified"] for r in trace["npz_load_ledger"]))
        self.assertEqual(trace["original_parent_mapping_completed"],1)
        self.assertEqual(trace["bound_adapter_attempted"],0)

    def test_proxy_failure_retains_completed_integer_work(self):
        request,pin=tiny_fixture(self.root,proxy=2); trace={}
        with fixture_pins(pin),self.assertRaises(ValueError): loader.audit_files(request,trace=trace)
        self.assertEqual(trace["bound_adapter_attempted"],1)
        self.assertEqual(trace["bound_adapter_completed"],0)
        core=trace["bound_adapter_trace"]["core_trace"]
        self.assertEqual(core["work"]["body_entries_completed"],25)
        self.assertEqual(core["work"]["head_entries_completed"],5)
        json.dumps(trace,allow_nan=False)

    def test_late_file_change_overrides_previously_completed_math(self):
        request,pin=tiny_fixture(self.root); trace={}
        original=bound.bind_and_audit
        def mutate(*args,**kwargs):
            out=original(*args,**kwargs)
            p=Path(request["artifacts"]["candidate"]["path"])
            with p.open("ab") as stream: stream.write(b"x")
            return out
        with fixture_pins(pin),patch.object(bound,"bind_and_audit",side_effect=mutate),self.assertRaises(ValueError):
            loader.audit_files(request,trace=trace)
        self.assertEqual(trace["bound_adapter_completed"],1)
        self.assertFalse(trace["completed"]); self.assertEqual(trace["status"],"failed")
        self.assertEqual(trace["post_binding_error_type"],"ValueError")
        json.dumps(trace,allow_nan=False)

    def test_dimension_guard_after_four_loads(self):
        request,pin=tiny_fixture(self.root); request["dimensions"]["feature"]=6; trace={}
        with fixture_pins(pin),self.assertRaises(ValueError): loader.audit_files(request,trace=trace)
        self.assertEqual(len(trace["npz_load_ledger"]),4)
        self.assertEqual(trace["bound_adapter_attempted"],0)

    def test_json_caps_symlink_and_trace_reuse(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}'):
            with self.assertRaises(ValueError): loader.json_bytes(raw)
        p=self.root/"source"; p.write_bytes(b"x"); q=self.root/"link"; q.symlink_to(p)
        for bad in (dict(ref(p),bytes=loader.MAX_FILE_BYTES+1),dict(ref(p),path=str(q))):
            trace={"file_read_ledger":[]}
            with self.assertRaises(ValueError): loader.read_reference(bad,"synthetic",trace)
            self.assertEqual(len(trace["file_read_ledger"]),1)
        trace={"retained":1}
        with self.assertRaises(ValueError): loader.audit_files({},trace=trace)
        self.assertEqual(trace,{"retained":1})


if __name__=="__main__": unittest.main(verbosity=2)
