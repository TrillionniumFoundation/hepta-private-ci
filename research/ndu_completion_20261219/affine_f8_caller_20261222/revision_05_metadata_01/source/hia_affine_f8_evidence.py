"""Require the actually saved full f7 proof and qualification; no future pins default."""
from hashlib import sha256
import json
import re
from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_f7_receipt import check_f7_receipt
from .hia_affine_f7_proof import OBLIGATIONS as F7_OBLIGATIONS
from .hia_affine_f8_binding import CALLEES

F7_SOURCE_FREEZE = "de72ddbe13c930f014b93f069d17e96e8044cf291250be3181cea25d97507a15"
F7_SOURCES = {
    "binding": "0b60f90d378bdaf18f62f45a4021e66ba3cd5e9f44525c81e81f470028aef252",
    "decode": "dc964b49ba18a309195c0e3862621d8a00ba865a316473dc42da9641d3ab88d0",
    "reference": "0455512b108984cbf3d49833fc6f62303a405f8eea06936fb46d842ad66e2a70",
    "summary": "829835a9eb4a94271c42c1f29e1cd7e4d2414752015dd6f5117bb9a69dcd588c",
    "machine": "93978e2d686be9de29b24ac17814806c9908584aab58308ad4cf810e3e137651",
    "dag": "55789a360da361fc6fc016eca4ecaded906a54388552e5cee4bf009a0d6913e3",
    "identity": "d4d592d0851934b7ab53bc551ca8fbd98203570abfc734179dc174cc916d7be3",
    "observable": "96375c18cc5f06b694b2d755178c329a599f71fe1d6481297eef620cc8458922",
    "proof": "3fd68d9936a6b509798df16881f3b768619003a9659be1b0f0b605f4011a7145",
    "receipt": "d88b646e90a08d6abfe21e5e45e54e5b9f5767055bf6cb556f6db90a2ff5d614"
}
METADATA = frozenset(("F7_PROOF.json","RESULT.json","OUTPUT_MANIFEST.json"))
CASE_NAMES = [
    "N01_actual_whole_function_binding",
    "N02_full_f7_conditional_proof",
    "N03_saved_query_custody",
    "N04_changed_full_image",
    "N05_middle_instruction_backedge",
    "N06_wrong_E8_target",
    "N07_missing_leaf_member",
    "N08_changed_leaf_query",
    "N09_missing_new_query",
    "N10_missing_text_premise",
    "N11_no_whole_promotion",
    "N12_missing_jam_lemma_count",
    "N13_high_bound_seven",
    "N14_low_bound_fiftyfour",
    "N15_f6_without_sticky",
    "N16_wrong_E8_return_word"
]


def f7_inventory(raw,pins):
    require(type(pins) is dict and set(pins) == METADATA,"three actual f7 metadata pins required")
    for name,row in pins.items():
        require(type(row) is dict and set(row) == {"bytes","sha256"}
                and type(row["bytes"]) is int and 0 < row["bytes"] <= 2097152
                and type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}",row["sha256"]),
                "actual f7 metadata pin shape")
    pin = pins["OUTPUT_MANIFEST.json"]
    require(type(raw) is bytes and len(raw) == pin["bytes"] <= 32768
            and sha256(raw).hexdigest() == pin["sha256"],"actual f7 complete manifest identity")
    doc = json.loads(raw)
    require(type(doc["files"]) is list and len(doc["files"]) == 24
            and doc["manifest_excludes_itself"] is True,"actual f7 complete original inventory")
    rows = {}
    for row in doc["files"]:
        require(type(row) is dict and set(row) == {"path","bytes","sha256"},"f7 original row shape")
        name = row["path"]
        require(type(name) is str and "\\" not in name
                and all(part not in ("",".","..") for part in name.split("/"))
                and name not in rows and name != "OUTPUT_MANIFEST.json"
                and type(row["bytes"]) is int and 0 < row["bytes"] <= 2097152
                and type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}",row["sha256"]),
                "f7 original member bounds")
        rows[name] = row
    require(doc["bytes"] == sum(r["bytes"] for r in rows.values()) <= 33554432-pin["bytes"],
            "f7 complete original byte cap")
    for name in ("F7_PROOF.json","RESULT.json"):
        require(rows[name] == dict(pins[name],path=name),"f7 metadata in original manifest")
    rows["OUTPUT_MANIFEST.json"] = dict(pin,path="OUTPUT_MANIFEST.json")
    return rows


def verify_f7(bundle,pins,expected_solver,leaf_contract,checkpoint):
    require(type(bundle) is dict and "OUTPUT_MANIFEST.json" in bundle,"actual f7 evidence bundle")
    rows = f7_inventory(bundle["OUTPUT_MANIFEST.json"],pins)
    require(set(bundle) == set(rows),"all 25 actual f7 original files")
    for name,row in rows.items():
        checkpoint()
        raw = bundle[name]
        require(type(raw) is bytes and len(raw) == row["bytes"]
                and sha256(raw).hexdigest() == row["sha256"],"f7 retained member:"+name)
    report,result = json.loads(bundle["F7_PROOF.json"]),json.loads(bundle["RESULT.json"])
    require(report["schema"] == "hepta.hia.affine-full-f7-validation.v1"
            and report["profile"] == "hia.affine-retained-flat.conditional-full-f7.x86_64.v1"
            and report["status"] == "smt_validated_full_f7_conditional_model"
            and report["complete"] is True and report["full_function_in_python_models"] is True
            and report["callee_frame_contracts_are_premises"] is True
            and report["first_error"] is None and report["solver"] == expected_solver,"actual full f7 proof")
    require(all(report[k] is False for k in ("whole_affine_lowering_refinement","hardware_ISA_proved",
            "production_adopted","serialized_receipt_authorizes_execution")),"f7 cannot promote")
    require(all(report["source_identity"].get("extension/hia_affine_f7_"+n+".py") == h
                for n,h in F7_SOURCES.items()),"exact complete f7 checker sources")
    subject = report["subject"]
    require(subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_image_sha256"] == PINS["image"][1]
            and subject["range"] == CALLEES["f7"]["range"]
            and subject["local_text_sha256"] == CALLEES["f7"]["sha256"],"same complete f7 Core/image")
    require(report["retained_callee_contracts"] == leaf_contract
            and subject["canonical_core_sha256"] == leaf_contract["canonical_core_sha256"],
            "independently reread 33 original f6 leaf files also bind f7")
    require(report["limits"]["model"]["combined_stack_bytes"] == 8192
            and report["counts"]["maximum_parent_stack_bytes"] <= 4096,"retained f7 nested frame")
    require(result["schema"] == "ndu.affine-f7-loop-caller-qualification.v1" and result["passed"] is True
            and result["source_revision"] == 5
            and result["first_error"] is None and result["cleanup_errors"] == []
            and all(result[k] is True for k in ("source_before_after_equal","inherited_before_after_equal",
                "compiler_before_after_equal","input_before_after_equal","retained_callee_before_after_equal"))
            and [r["name"] for r in result["cases"]] == CASE_NAMES
            and all(r["passed"] is True for r in result["cases"])
            and result["not_run_cases"] == result["attempted_not_passed"] == 0
            and result["new_solver_checks"] == {"planned_max":11,"started":11,"returned":11,
                "answers":{"sat":5,"unsat":6,"unknown":0}},"actual complete f7 qualification")
    require(all(result[k] == 0 for k in ("new_Native_calls","new_HIA_compiler_calls",
                "neural_model_calls","prior_callee_solver_replays")),"retained f7 work scope")
    check_f7_receipt(report,lambda name:bundle["queries/"+name])
    wanted = set(METADATA)
    for i,(q,(name,answer)) in enumerate(zip(report["obligations"],F7_OBLIGATIONS)):
        checkpoint()
        filename = "f7-"+str(i).zfill(2)+"-"+name+".smt2"
        path = "queries/"+filename
        require(q["query_file"] == filename and q["result"] == answer
                and json.loads(bundle[path+".result.json"]) == q,"actual f7 primary pair")
        wanted.update((path,path+".result.json"))
    counter = []
    for case in result["cases"]:
        if "query" not in case:
            continue
        q = case["query"]
        path = "counterexamples/"+q["query_file"]
        require(q["function"] == "f7" and q["started"] is True and q["returned"] is True
                and q["expected"] == q["result"] == "sat"
                and q["query_bytes"] == len(bundle[path]) <= 1048576
                and q["query_sha256"] == sha256(bundle[path]).hexdigest()
                and json.loads(bundle[path+".result.json"]) == q,"actual f7 countermodel pair")
        counter.append(case["name"])
        wanted.update((path,path+".result.json"))
    require(counter == CASE_NAMES[-4:] and set(bundle) == wanted,"complete actual f7 query/result closure")
    checkpoint()
    return {"status":"retained_full_f7_conditional_model_contract","files":25,
            "bytes":sum(map(len,bundle.values())),"canonical_core_sha256":subject["canonical_core_sha256"],
            "solver":expected_solver,"metadata_pins":pins,"expected_source_freeze":F7_SOURCE_FREEZE,
            "transitive_f6":report["retained_callee_contracts"],"new_callee_solver_checks":0,
            "retained_proof_assumptions":list(report["assumptions"]),
            "observable_reduction_profile":report["observable_reduction"]["profile"],
            "observable_reduction_equivalence_scope":report["observable_reduction"]["equivalence_scope"],
            "combined_child_stack_bytes":8192,"whole_affine_proved":False,
            "H_scope":"Root separately binds actual H0/full streams and publication; this API never queries H",
            "additional_caller_loader_premises":"immutable text and 12288-byte complete writable separation"}
