"""Consume one actually bound full f12 result; missing final actual pins cannot pass."""
from hashlib import sha256
import json
import re
from .hia_safe_core import ARTIFACT_OBLIGATIONS,require
from .hia_affine_leaf_binding import PINS
from .hia_affine_f12_receipt import check_f12_receipt
from .hia_affine_f13_binding import CALLEES

F12_SOURCE_FREEZE = "6052b420d50a3601ea677d13d1e5a893a017050b7c9aaf7ee6e80d4e63500dd6"
F12_SOURCES = {
    "binding":"fa4e36713be93793dd7ad25d45350a6cca795585b20229f37a2faf6762992aa0",
    "decode":"707097d697b4815795d02c9f21ade402b0c870024bab7104404223c6d0a40c8e",
    "reference":"c5ea0b396d1aac412c8a5fea7b503665473ee626c656736bc85d3530bada593d",
    "summary":"fbd8c47ebf122207dabcc1bbf0fd5c4e465303425ce0b14123a4c31da93e72ef",
    "machine":"701dae57d166562b39ec0c5c5dc1f20513e256f5297ee6a73229aba844fdc003",
    "evidence":"a71573b1b12f574d05e1cdd98c8ea720c13bd0f88ab447102a620f7cb1503dc9",
    "proof":"378114fa9c8252894485fc2b90391b5211d9a5836e8e01fd94baae701fd3c59b",
    "receipt":"98c4a22462899af5ab82614325bbbed1f7a41b0eae1f585b989a9a9021433dd4",
}
METADATA = frozenset(("F12_PROOF.json","RESULT.json","OUTPUT_MANIFEST.json"))


def f12_inventory(raw,pins):
    require(type(pins) is dict and set(pins) == METADATA,"three actual f12 metadata pins required")
    for name,row in pins.items():
        require(type(row) is dict and set(row) == {"bytes","sha256"}
                and type(row["bytes"]) is int and 0 < row["bytes"] <= 2097152
                and type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}",row["sha256"]),
                "actual f12 metadata pin shape")
    pin = pins["OUTPUT_MANIFEST.json"]
    require(type(raw) is bytes and len(raw) == pin["bytes"] <= 32768
            and sha256(raw).hexdigest() == pin["sha256"],"actual f12 complete manifest identity")
    doc = json.loads(raw)
    require(type(doc["files"]) is list and len(doc["files"]) == 20
            and doc["manifest_excludes_itself"] is True,"actual f12 complete original inventory")
    rows = {}
    for row in doc["files"]:
        require(type(row) is dict and set(row) == {"path","bytes","sha256"},"f12 original row shape")
        name = row["path"]
        require(type(name) is str and "\\" not in name
                and all(part not in ("",".","..") for part in name.split("/"))
                and name not in rows and name != "OUTPUT_MANIFEST.json"
                and type(row["bytes"]) is int and 0 < row["bytes"] <= 2097152
                and type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}",row["sha256"]),
                "f12 original member bounds")
        rows[name] = row
    require(doc["bytes"] == sum(r["bytes"] for r in rows.values()) <= 33554432-pin["bytes"],
            "f12 complete original byte cap")
    for name in ("F12_PROOF.json","RESULT.json"):
        require(rows[name] == dict(pins[name],path=name),"f12 metadata in original manifest")
    rows["OUTPUT_MANIFEST.json"] = dict(pin,path="OUTPUT_MANIFEST.json")
    return rows


def verify_f12(bundle,pins,expected_solver,checkpoint):
    require(type(bundle) is dict and "OUTPUT_MANIFEST.json" in bundle,"actual f12 evidence bundle")
    rows = f12_inventory(bundle["OUTPUT_MANIFEST.json"],pins)
    require(set(bundle) == set(rows),"all 21 actual f12 original files")
    for name,row in rows.items():
        checkpoint()
        raw = bundle[name]
        require(type(raw) is bytes and len(raw) == row["bytes"]
                and sha256(raw).hexdigest() == row["sha256"],"f12 retained member:"+name)
    report,result = json.loads(bundle["F12_PROOF.json"]),json.loads(bundle["RESULT.json"])
    require(report["schema"] == "hepta.hia.affine-full-f12-validation.v1"
            and report["profile"] == "hia.affine-retained-flat.conditional-full-f12.x86_64.v1"
            and report["status"] == "smt_validated_full_f12_conditional_model"
            and report["complete"] is True and report["full_function_in_python_models"] is True
            and report["callee_frame_contracts_are_premises"] is True
            and report["first_error"] is None and report["solver"] == expected_solver,"actual full f12 proof")
    require(all(report[k] is False for k in ("whole_affine_lowering_refinement","hardware_ISA_proved",
            "production_adopted","serialized_receipt_authorizes_execution")),"f12 cannot promote")
    require(all(report["source_identity"].get("extension/hia_affine_f12_"+n+".py") == h
                for n,h in F12_SOURCES.items()),"exact complete f12 checker sources")
    subject = report["subject"]
    require(subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_image_sha256"] == PINS["image"][1]
            and subject["range"] == CALLEES["f12"]["range"]
            and subject["local_text_sha256"] == CALLEES["f12"]["sha256"],"same complete f12 Core/image")
    require(report["limits"]["model"]["combined_stack_bytes"] == 8192
            and report["counts"]["maximum_parent_stack_bytes"] <= 4096,"retained f12 nested frame")
    require(result["schema"] == "ndu.affine-f12-caller-qualification.v1" and result["passed"] is True
            and result["first_error"] is None and result["cleanup_errors"] == []
            and all(result[k] is True for k in ("source_before_after_equal","inherited_before_after_equal",
                "compiler_before_after_equal","input_before_after_equal","retained_callee_before_after_equal"))
            and len(result["cases"]) == 14 and all(r["passed"] is True for r in result["cases"])
            and result["not_run_cases"] == result["attempted_not_passed"] == 0
            and result["new_solver_checks"] == {"planned_max":9,"started":9,"returned":9,
                "answers":{"sat":5,"unsat":4,"unknown":0}},"actual complete f12 qualification")
    require(all(result[k] == 0 for k in ("new_Native_calls","new_HIA_compiler_calls",
                "neural_model_calls","prior_callee_solver_replays")),"retained f12 work scope")
    check_f12_receipt(report,lambda name:bundle["queries/"+name])
    wanted = set(METADATA)
    for i,(q,(name,answer)) in enumerate(zip(report["obligations"],ARTIFACT_OBLIGATIONS)):
        checkpoint()
        filename = "f12-"+str(i).zfill(2)+"-"+name+".smt2"
        path = "queries/"+filename
        require(q["query_file"] == filename and q["result"] == answer
                and json.loads(bundle[path+".result.json"]) == q,"actual f12 primary pair")
        wanted.update((path,path+".result.json"))
    counter = []
    for case in result["cases"]:
        if "query" not in case:
            continue
        q = case["query"]
        path = "counterexamples/"+q["query_file"]
        require(q["function"] == "f12" and q["started"] is True and q["returned"] is True
                and q["expected"] == q["result"] == "sat"
                and q["query_bytes"] == len(bundle[path]) <= 1048576
                and q["query_sha256"] == sha256(bundle[path]).hexdigest()
                and json.loads(bundle[path+".result.json"]) == q,"actual f12 countermodel pair")
        counter.append(case["name"])
        wanted.update((path,path+".result.json"))
    require(counter == ["F11_argument_slot_mutant","F12_return_word_mutant",
                       "F13_abort_external_write_mutant","F14_preserved_register_mutant"]
            and set(bundle) == wanted,"complete actual f12 query/result closure")
    checkpoint()
    return {"status":"retained_full_f12_conditional_model_contract","files":21,
            "bytes":sum(map(len,bundle.values())),"canonical_core_sha256":subject["canonical_core_sha256"],
            "solver":expected_solver,"metadata_pins":pins,"expected_source_freeze":F12_SOURCE_FREEZE,
            "transitive_f10_f11":report["retained_callee_contracts"],"new_callee_solver_checks":0,
            "combined_child_stack_bytes":8192,"whole_affine_proved":False,
            "H_scope":"Root separately binds actual H0/full streams and publication; this API never queries H",
            "additional_caller_loader_premises":"immutable text and 12288-byte complete writable separation"}
