"""Read saved, fixed leaf proof bytes without running a leaf query again."""
from hashlib import sha256
import json
from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS, LEAVES
from .hia_affine_leaf_receipt import check_local_receipt

ROOT = "/home/qian-qi/.cache/ndu-affine-local-leaf-checker-source-282018167c22-v1/revision_02/qualification_run_v1"
FIXED = {
    "LOCAL_PROOF.json": (16325,"933f4597ce2af737bc1cb1cdd1369f94a2871cdac3846126302f61e8dc945670"),
    "RESULT.json": (5848,"46e5907c9ef9235b38bef6935df47082200f20e6a934072d1fdd450b70958597"),
    "OUTPUT_MANIFEST.json": (6256,"07bbe2497eb2e74f847dd5232ed88b29496f9f2d5957383ec5dc159b03976f5a"),
}
LOCAL_SOURCE_HASHES = {
    "hia_affine_leaf_binding.py":"8d9d6be23ba93db4b5ba9250625dd8d3bada667ee93ad9acf3ead6a26e8831f3",
    "hia_affine_leaf_decode.py":"87275eac0777d68d09b572ce901506bd72b17c7b4f78212b34f3b72e2afea987",
    "hia_affine_leaf_reference.py":"6d9d877102ccc6f7f36e6957acb90c491f512a85257ddc122689a01e4ff23f9a",
    "hia_affine_leaf_machine.py":"c1c379dfd31e4285f960c85037ed333a747510089d6547f8f5e817ec6379cbfe",
    "hia_affine_leaf_proof.py":"c19c5c8fbcfdfec282a779f0dbc8323b1b4fbc730ab087db095e38557d4c7fcf",
    "hia_affine_leaf_receipt.py":"ded5974e8fa233dff47ed26236868e4ddce6dadbc5746fddaa5796f9e5f1b768",
}


def leaf_inventory(manifest_raw):
    n,h = FIXED["OUTPUT_MANIFEST.json"]
    require(type(manifest_raw) is bytes and len(manifest_raw) == n
            and sha256(manifest_raw).hexdigest() == h, "saved leaf manifest identity")
    manifest = json.loads(manifest_raw)
    require(manifest["manifest_excludes_itself"] is True
            and manifest["bytes"] == 122109 and len(manifest["files"]) == 32,
            "saved leaf complete manifest")
    rows = {r["path"]:r for r in manifest["files"]}
    require(len(rows) == 32 and sum(r["bytes"] for r in rows.values()) == 122109,
            "saved leaf unique member inventory")
    for name,(size,digest) in FIXED.items():
        if name != "OUTPUT_MANIFEST.json":
            require(rows[name] == {"path":name,"bytes":size,"sha256":digest},
                    "saved leaf metadata in manifest")
    rows["OUTPUT_MANIFEST.json"] = {"path":"OUTPUT_MANIFEST.json","bytes":n,"sha256":h}
    return rows


def verify_leaf_evidence(bundle, expected_solver, checkpoint):
    require(type(bundle) is dict and len(bundle) == 33, "exact 33 saved leaf files")
    rows = leaf_inventory(bundle["OUTPUT_MANIFEST.json"])
    require(set(bundle) == set(rows), "saved leaf exact file set")
    for name,row in rows.items():
        checkpoint()
        raw = bundle[name]
        require(type(raw) is bytes and len(raw) == row["bytes"]
                and sha256(raw).hexdigest() == row["sha256"], "saved leaf member identity:"+name)
    require(sum(len(v) for v in bundle.values()) == 128365, "saved leaf complete byte total")
    report,result = json.loads(bundle["LOCAL_PROOF.json"]),json.loads(bundle["RESULT.json"])
    require(result["passed"] is True and result["first_error"] is None
            and result["cleanup_errors"] == []
            and result["source_before_after_equal"] is True
            and result["compiler_before_after_equal"] is True
            and result["retained_inputs_before_after_equal"] is True
            and result["compiler_files"] == 1080
            and result["not_run_case_count"] == result["attempted_not_passed_case_count"] == 0
            and len(result["cases"]) == 18 and all(r["passed"] is True for r in result["cases"]),
            "saved leaf qualification complete")
    require(report["solver"] == expected_solver and report["complete"] is True
            and report["status"] == "smt_validated_local", "saved leaf solver/outcome")
    require(all(report["source_identity"].get("local/"+name) == h
                for name,h in LOCAL_SOURCE_HASHES.items()), "saved leaf checker source")
    check_local_receipt(report,lambda name:bundle["queries/"+name])
    expected_names = {"LOCAL_PROOF.json","RESULT.json","OUTPUT_MANIFEST.json"}
    for row in report["obligations"]:
        checkpoint()
        q = "queries/"+row["query_file"]
        expected_names.update((q,q+".result.json"))
        require(json.loads(bundle[q+".result.json"]) == row, "saved leaf separate query result")
    require(set(bundle) == expected_names, "saved leaf no missing/extra query pair")
    require(report["subject"]["provenance"] ==
            {k:{"bytes":n,"sha256":h} for k,(n,h) in PINS.items()},
            "same original source/image provenance")
    for row in report["leaves"]:
        start,end,arity,typ,frame,h = LEAVES[row["function"]]
        require(row["range"] == [start,end] and row["text_sha256"] == h
                and row["frame_bytes"] == frame and row["maximum_stack_bytes"] <= 4096,
                "saved leaf frame/range")
    return {
        "status":"retained_local_model_evidence","files":33,"bytes":128365,
        "local_proof_sha256":FIXED["LOCAL_PROOF.json"][1],
        "qualification_result_sha256":FIXED["RESULT.json"][1],
        "manifest_sha256":FIXED["OUTPUT_MANIFEST.json"][1],
        "original_H_job":"1a2a8db058d-d253-1e1e9",
        "original_H_evidence_scope":"Root separately verified H0 and complete streams; this API does not query H",
        "solver":report["solver"],"canonical_core_sha256":report["subject"]["canonical_core_sha256"],
        "leaf_query_count":15,"new_leaf_solver_calls":0,
        "immutable_text_and_writable_separation":"additional explicit caller/loader premise, not observed mapping",
        "whole_affine_proved":False,
    }
