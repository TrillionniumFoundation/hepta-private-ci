"""Create-only packaging of already AST-checked source; no candidate import."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parent.parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(name, obj):
    raw = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n").encode()
    path = ROOT / name
    with path.open("xb") as out:
        out.write(raw)
    if path.read_bytes() != raw:
        raise ValueError("packaging readback mismatch")
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def main():
    names = (
        "DENSE_NATIVE_C0_PATCH_MAP_ZH.md", "DENSE_PATCH_PINS.json", "PLAN.json",
        "PROTOCOL_ZH.md", "ROOT_PUBLICATION.template.json", "STATIC_REPORT.json",
        "source/CASE_TABLE.json", "source/SOURCE_MANIFEST.json",
        "source/floor_contract.py", "source/independent_reference.py",
        "source/qualification_cases.py", "source/quotient_error_bounds.py",
        "source/retention.py", "source/run_qualification.py",
    )
    files = {name: (ROOT / name).read_text() for name in names}
    mf = json.loads(files["source/SOURCE_MANIFEST.json"])
    mf_sha = sha(files["source/SOURCE_MANIFEST.json"].encode())
    for row in mf["files"]:
        raw = (ROOT / "source" / row["path"]).read_bytes()
        if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
            raise ValueError("source manifest mismatch")
    original = ROOT.parent / "ndu_ndu_sufficient_quotient_20261226_v1" / "quotient_error_bounds.py"
    if original.read_bytes() != (ROOT / "source/quotient_error_bounds.py").read_bytes():
        raise ValueError("frozen theory helper changed")
    plan = json.loads(files["PLAN.json"])
    static = json.loads(files["STATIC_REPORT.json"])
    if plan["source_manifest_sha256"] != mf_sha or static["source_manifest"]["sha256"] != mf_sha:
        raise ValueError("plan/static manifest differs")
    if len(static["AST_compile_only"]) != 6:
        raise ValueError("static AST count")
    for row in static["AST_compile_only"]:
        raw = Path(row["path"]).read_bytes()
        if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
            raise ValueError("static source identity differs")
    rows = []
    for name, value in files.items():
        raw = value.encode()
        rows.append({"path": name, "bytes": len(raw), "sha256": sha(raw),
                     "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode()
                                               + b"\0" + raw).hexdigest()})
    index = {"schema": "ndu.quotient-fraction.packet-index.v1", "files": rows,
             "files_count": len(rows), "source_payloads": 7,
             "source_manifest_members": 8, "python_ast_count": 6,
             "imports_or_candidate_execution": 0}
    index_info = write_new("FILE_INDEX.json", index)
    packet = {
        "schema": "ndu.quotient-fraction.source-packet.v1", "status": "SOURCE_ONLY_NOT_RUN",
        "source_directory": plan["source_directory"], "profile_root": plan["profile_root"],
        "files": files, "file_index": index, "source_manifest_sha256": mf_sha,
        "expected": plan["expected"],
        "old_theory_directory": str(original.parent),
        "old_theory_packet_sha256": "eca505651ea328d2f44d4066bac493b4a6c6ab35a3913e47c45db88daf242764",
        "old_theory_modified": False, "new_normal_jobs": 0,
        "new_scientific_executions": 0, "dense_connection_implemented": False,
    }
    packet_info = write_new("SOURCE_PACKET.json", packet)
    saved = json.loads((ROOT / "SOURCE_PACKET.json").read_bytes())
    if saved != packet:
        raise ValueError("full packet readback differs")
    for name, value in saved["files"].items():
        if value.encode() != (ROOT / name).read_bytes():
            raise ValueError("packet member readback differs")
    receipt_info = write_new("PACKAGING_RECEIPT.json", {
        "schema": "ndu.quotient-fraction.packaging-receipt.v1",
        "operation": "source/hash packaging only; reused completed AST report; no candidate imports or invocation",
        "packet": packet_info, "index": index_info, "file_count": 14,
        "source_payload_count": 7, "source_manifest_count": 1,
        "all_members_full_readback_equal": True, "original_helper_full_bytes_equal": True,
        "static_report_full_hash_rows_equal": True, "normal_h_jobs_started": 0,
        "case_functions_called": 0, "old_model_or_science_runs": 0,
        "python_for_packaging": sys.version,
        "previous_dispatch_lost": "exec runtime replaced; subsequent exact file listing found all four packaging outputs absent; this create-only run did not replay candidate work",
    })
    handoff = {
        "schema": "ndu.quotient-fraction.handoff.v1", "status": "FROZEN_SOURCE_ONLY_AWAIT_ROOT_REVIEW",
        "packet": packet_info, "index": index_info, "packaging_receipt": receipt_info,
        "static_report": {"path": str(ROOT / "STATIC_REPORT.json"),
                          "bytes": len(files["STATIC_REPORT.json"].encode()),
                          "sha256": sha(files["STATIC_REPORT.json"].encode())},
        "source_manifest_sha256": mf_sha, "source_files": 8, "packet_members": 14,
        "fixed_matrix": plan["expected"], "independent_reference_function_returns": 6,
        "exp_log_calls": 0, "candidate_imports": 0, "candidate_scientific_executions": 0,
        "normal_h_jobs_started": 0, "remote_materialization": False,
        "command_contract": plan["command_contract"],
        "normal_control_contract": plan["normal_h_control_contract"],
        "science_limits": plan["science_limits"],
        "dense_patch_map": {"path": str(ROOT / "DENSE_NATIVE_C0_PATCH_MAP_ZH.md"),
                            "bytes": len(files["DENSE_NATIVE_C0_PATCH_MAP_ZH.md"].encode()),
                            "sha256": sha(files["DENSE_NATIVE_C0_PATCH_MAP_ZH.md"].encode())},
        "dense_patch_status": "precise source map only, not implemented; existing work() rejection retained",
        "no_ref_changes": True, "old_theory_unchanged": True,
    }
    handoff_info = write_new("HANDOFF.json", handoff)
    print(json.dumps({"packet": packet_info, "handoff": handoff_info,
                      "index": index_info, "receipt": receipt_info,
                      "source_manifest_sha256": mf_sha,
                      "expected": plan["expected"], "source_only": True}, sort_keys=True))


if __name__ == "__main__":
    main()
