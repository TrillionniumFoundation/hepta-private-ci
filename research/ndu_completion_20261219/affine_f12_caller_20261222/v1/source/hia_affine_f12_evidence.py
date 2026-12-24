"""Read fixed callee evidence without rerunning any retained query."""
from hashlib import sha256
import json
from .hia_safe_core import ARTIFACT_OBLIGATIONS,require
from .hia_affine_leaf_binding import PINS
from .hia_affine_call_evidence import verify_leaf_evidence
from .hia_affine_f12_binding import CALLEES

F10_ROOT = "/home/qian-qi/.cache/ndu-affine-f10-loop-checker-source-282018167c22-v1/qualification_run_v1"
FIXED = {
    "F10_PROOF.json":(10956,"7161c4385e5bd04ee3b42cd834dbc43b30b11ce1e43c390964be913d2ac3c783"),
    "RESULT.json":(8217,"db6f8456f0345bc237afeb2e439c60915263137c454dcdb10a2a5ff5d9616765"),
    "OUTPUT_MANIFEST.json":(4255,"4444c494ac926062a0ad1d113034a72d0673cba4d7276b0a73511be8136adc85"),
}
F10_SOURCES = {
    "binding":"13fb9bfc090c2420cdad5b72412d2fa25fa4833e5e8febcfad2370eedc608260",
    "decode":"7b7889ca313e1a0f916502ec8d2b7179edb2e97b7f0d719009cb8cadcc2becec",
    "reference":"e15ff08a95d7112c762bc371cbd111b680dc8fd8f17dfb95eacdbd2a23da8a4e",
    "machine":"2066af88f45ccd9db73b1c59faabf3434d0cce6b6cf53635ee6dcc589b4654b3",
    "proof":"600874af4c422f4fde6e4f294db11b17ac113694a140f993e1b082c910f8be08",
    "receipt":"c7f1068c71aef5846ce389f36977edbb4b137eab45b607ae0f87a6bc831a2181",
}


def f10_inventory(raw):
    n,h = FIXED["OUTPUT_MANIFEST.json"]
    require(type(raw) is bytes and len(raw) == n and sha256(raw).hexdigest() == h,
            "fixed complete f10 manifest")
    doc = json.loads(raw)
    rows = {r["path"]:r for r in doc["files"]}
    require(doc["manifest_excludes_itself"] is True and len(doc["files"]) == len(rows) == 22
            and doc["bytes"] == sum(r["bytes"] for r in rows.values()) == 2320446,
            "f10 exact original inventory")
    for name,(size,digest) in FIXED.items():
        if name != "OUTPUT_MANIFEST.json":
            require(rows[name] == {"path":name,"bytes":size,"sha256":digest},"f10 metadata in manifest")
    rows["OUTPUT_MANIFEST.json"] = {"path":"OUTPUT_MANIFEST.json","bytes":n,"sha256":h}
    return rows


def verify_callees(leaf_bundle,f10_bundle,expected_solver,checkpoint):
    leaf = verify_leaf_evidence(leaf_bundle,expected_solver,checkpoint)
    rows = f10_inventory(f10_bundle["OUTPUT_MANIFEST.json"])
    require(type(f10_bundle) is dict and set(f10_bundle) == set(rows),"all 23 f10 original files")
    for name,row in rows.items():
        checkpoint()
        raw = f10_bundle[name]
        require(type(raw) is bytes and len(raw) == row["bytes"]
                and sha256(raw).hexdigest() == row["sha256"],"f10 retained member:"+name)
    report,result = json.loads(f10_bundle["F10_PROOF.json"]),json.loads(f10_bundle["RESULT.json"])
    require(sum(map(len,f10_bundle.values())) == 2324701,"complete f10 original byte total")
    require(report["schema"] == "hepta.hia.affine-f10-loop-validation.v1"
            and report["profile"] == "hia.affine-retained-flat.full-f10-loop.x86_64.v1"
            and report["status"] == "smt_validated_full_f10_model"
            and report["complete"] is True and report["full_function_in_python_models"] is True
            and report["first_error"] is None and report["solver"] == expected_solver,"f10 actual proof")
    require(all(report[k] is False for k in ("whole_affine_lowering_refinement","hardware_ISA_proved",
            "production_adopted","serialized_receipt_authorizes_execution")),"callee proof cannot promote")
    require("The full fixed text is IMMUTABLE and DISJOINT from writable result and stack."
            in report["assumptions"],"f10 preserved code premise")
    require(all(report["source_identity"].get("extension/hia_affine_f10_"+n+".py") == h
                for n,h in F10_SOURCES.items()),"f10 actual checker source identity")
    subject = report["subject"]
    require(subject["canonical_core_sha256"] == leaf["canonical_core_sha256"]
            and subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_image_sha256"] == PINS["image"][1]
            and subject["range"] == CALLEES["f10"]["range"]
            and subject["local_text_sha256"] == CALLEES["f10"]["sha256"],"same image/Core callee facts")
    require(result["schema"] == "ndu.affine-f10-loop-qualification.v1" and result["passed"] is True
            and result["first_error"] is None and result["cleanup_errors"] == []
            and all(result[k] is True for k in ("source_before_after_equal","inherited_before_after_equal",
                "compiler_before_after_equal","input_before_after_equal"))
            and len(result["cases"]) == 10 and all(r["passed"] is True for r in result["cases"])
            and result["not_run_cases"] == result["attempted_not_passed"] == 0
            and result["new_solver_checks"] == {"planned_max":10,"started":10,"returned":10,
                "answers":{"sat":4,"unsat":6,"unknown":0}},"f10 complete original qualification")
    expected = ARTIFACT_OBLIGATIONS+(("loop_header_invariant_and_no_cutoff","unsat"),
                                    ("no_abort_and_exact_u64_bit_length","unsat"))
    require(len(report["obligations"]) == 7,"f10 complete obligations")
    wanted = set(FIXED)
    for i,(q,(name,answer)) in enumerate(zip(report["obligations"],expected)):
        checkpoint()
        filename = "f10-"+str(i).zfill(2)+"-"+name+".smt2"
        path = "queries/"+filename
        require(q["function"] == "f10" and q["name"] == name and q["expected"] == answer
                and q["query_file"] == filename and q["started"] is True and q["returned"] is True
                and q["result"] == answer and q["query_bytes"] == len(f10_bundle[path])
                and q["query_sha256"] == sha256(f10_bundle[path]).hexdigest()
                and json.loads(f10_bundle[path+".result.json"]) == q,"f10 saved query/result pair")
        wanted.update((path,path+".result.json"))
    for case in result["cases"]:
        if "query" in case:
            q = case["query"]
            path = "counterexamples/"+q["query_file"]
            require(q["started"] is True and q["returned"] is True and q["result"] == "sat"
                    and q["query_bytes"] == len(f10_bundle[path])
                    and q["query_sha256"] == sha256(f10_bundle[path]).hexdigest()
                    and json.loads(f10_bundle[path+".result.json"]) == q,"f10 saved countermodel pair")
            wanted.update((path,path+".result.json"))
    require(set(f10_bundle) == wanted and report["counts"]["core"]["complete"] is True
            and report["counts"]["maximum_stack_bytes"] <= 4096,"f10 complete frame evidence")
    checkpoint()
    return {"status":"retained_f10_f11_model_contracts","files":56,"bytes":2453066,
            "canonical_core_sha256":leaf["canonical_core_sha256"],"solver":expected_solver,
            "f11_leaf":leaf,"f10_proof_sha256":FIXED["F10_PROOF.json"][1],
            "f10_result_sha256":FIXED["RESULT.json"][1],"f10_manifest_sha256":FIXED["OUTPUT_MANIFEST.json"][1],
            "f10_original_H_job":"1a2a907df97-d253-1e7c0","new_callee_solver_checks":0,
            "H_scope":"Root separately observes actual H0/full streams; this API never queries H",
            "immutable_text_and_combined_writable_separation":"explicit additional caller/loader premise",
            "whole_affine_proved":False}
