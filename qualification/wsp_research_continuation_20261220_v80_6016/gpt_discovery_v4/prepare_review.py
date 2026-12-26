"""Freeze source evidence and a finite qualification request; no engine run."""
from pathlib import Path
import ast
import hashlib
import json
import os
import shutil
import sys

ROOT = Path(__file__).resolve().parent
COMMIT = "588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def item(path):
    raw = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(raw), "sha256": sha(raw)}


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
    path = ROOT / name
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return item(path)


code = [ROOT / "source" / name for name in ("bounded_dag.py", "candidate_words.py", "run_graph_once.py")]
code += [ROOT / "qualification/qualify_local_once.py"]
parsed = {p.name: ast.parse(p.read_text()) for p in code}
tests = [node.name for node in ast.walk(parsed["qualify_local_once.py"])
         if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
assert len(tests) == 25
source_files = [item(p) for p in code]
freeze = save("SOURCE_FREEZE.json", {
    "schema": "wsp-v4-bounded-local-source-freeze-v1", "files": source_files,
    "status": "SOURCE_FROZEN_NO_QUALIFICATION_OR_MODEL_EXECUTION", "syntax_ast_parse": "passed",
    "named_qualification_tests": sorted(tests), "test_invocations": 0,
    "target_calls": 0, "editor_calls": 0, "provider_calls": 0})

primary = ROOT / "native_route/primary"
bindings, projections = [], []
for name in ("hia_provider.rs", "hia_contract.rs", "Cargo.toml", "hia_tool_catalog.json", "hia_tool_catalog_c703_native_v1.json"):
    path = primary / name
    raw = path.read_bytes()
    repository_path = "Cargo.toml" if name == "Cargo.toml" else "src/mcp/" + name
    retrieval_name = name + (".rpc.json" if name.endswith(".json") else ".json")
    response = json.loads((ROOT / "native_route/retrieval" / retrieval_name).read_text())
    actual = response["structuredContent"]
    assert raw == actual["content"].encode("utf-8")
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    assert blob == actual["sha"]
    bindings.append({**item(path), "git_blob_sha": blob,
                     "url": f"https://github.com/TrillionniumFoundation/hepta-runtime/blob/{COMMIT}/{repository_path}",
                     "retrieval": "native_route/retrieval/" + retrieval_name})
    if name.endswith(".json"):
        catalog = json.loads(raw)
        tools = {entry["name"]: entry for entry in catalog["tools"]}
        projections.append({"source": item(path), "registered_tool_names": list(tools),
                            "candidate_input": tools["hia_candidate"]["inputSchema"],
                            "context_budget": tools["hia_context"]["inputSchema"]["properties"]["budget"],
                            "evaluate_input_required": tools["hia_evaluate"]["inputSchema"]["required"],
                            "scope": "No GPT/completion tool in this fixed catalog; not a universal absence claim."})
save("native_route/PRIMARY_SOURCE_BINDINGS.json", {
    "schema": "wsp-v4-native-editor-route-source-bindings-v1", "commit": COMMIT,
    "sources": bindings, "installed_binary_attestation": False,
    "credential_or_environment_access": False, "native_or_editor_calls": 0})
save("native_route/CATALOG_CONTRACT_PROJECTION.json", projections)

seed = ROOT.parent / "wsp_gpt_discovery_v4_proposal/seed/ORIGINAL_2688.f32le"
seed_raw = seed.read_bytes()
assert len(seed_raw) == 10752 and sha(seed_raw) == "28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28"
timeout = shutil.which("timeout")
assert timeout and Path(timeout).is_absolute() and Path(sys.executable).is_absolute()
output = ROOT / "qualification/actual_v1"
assert not output.exists()
command = [timeout, "--signal=TERM", "--kill-after=5", "120", sys.executable, "-B",
           str(ROOT / "qualification/qualify_local_once.py"), "--output", str(output)]
protocol = save("PROTOCOL_FINITE_QUALIFICATION.json", {
    "schema": "wsp-v4-finite-local-qualification-protocol-v1", "status": "PROPOSED_NOT_EXECUTED",
    "source_freeze": freeze, "named_tests": sorted(tests), "expected_named_test_count": 25,
    "normal_bounded_child_launches_max": 1, "normal_child_cpu_seconds": 30,
    "normal_child_wall_seconds": 60, "normal_child_address_space_bytes": 1073741824,
    "qualification_outer_wall_seconds": 120, "new_target_model_calls": 0,
    "new_editor_calls": 0, "new_provider_calls": 0, "new_model_downloads": 0, "training_steps": 0,
    "original_support_input": {"path": str(seed), "bytes": len(seed_raw), "sha256": sha(seed_raw)},
    "all_synthetic_programs_labelled_qualification_not_editor_discovery": True,
    "exact_norm_oracle_boundary": "4 is accepted; 4+2^-298 is rejected",
    "fault_crash_timeout_storage_failure_or_exhaustion_injection": False,
    "test_input_size_scope": "small finite arrays and four tiny synthetic full tensors; oversized cases use descriptors only",
    "whole_qwen_model_loaded": False, "native_3072_qualification": False,
    "result_policy": "One run only. Preserve every failure and raw output. A corrected source requires a separately named reviewed revision; never overwrite an original result.",
    "files_written_expected_max_bytes": 2097152})
request = save("QUALIFICATION_REQUEST.json", {
    "schema": "wsp-v4-finite-local-qualification-request-v1", "status": "AWAITING_ROOT_SOURCE_REVIEW",
    "source_files": source_files, "protocol": protocol, "command_argv": command,
    "working_directory": str(ROOT.parent), "output_directory": str(output), "single_invocation": True,
    "after_review_exec_command": {"cmd": " ".join(command), "workdir": str(ROOT.parent),
                                  "yield_time_ms": 1000, "max_output_tokens": 5000},
    "target_calls_authorized_by_this_request": 0, "editor_calls_authorized_by_this_request": 0,
    "cloud_calls_authorized_by_this_request": 0})
review_files = [ROOT / name for name in ("SOURCE_FREEZE.json", "QUALIFICATION_REQUEST.json",
    "PROTOCOL_FINITE_QUALIFICATION.json", "ENGINE_CONTRACT_ZH.md", "README.md",
    "native_route/EDITOR_ROUTE_SOURCE_REVIEW_ZH.md", "native_route/PRIMARY_SOURCE_BINDINGS.json",
    "native_route/CATALOG_CONTRACT_PROJECTION.json")]
review_files += code
ready = save("READY_FOR_ROOT_REVIEW.json", {
    "schema": "wsp-v4-local-engine-ready-for-review-v1", "status": "SOURCE_REVIEW_ONLY_NOT_QUALIFIED",
    "files": [item(p) for p in review_files], "request": request,
    "new_target_calls": 0, "new_editor_calls": 0,
    "no_claim_of_scientific_improvement_or_hia_language_support": True})
print(json.dumps({"ready": ready, "source_freeze": freeze, "qualification_request": request,
                  "status": "source prepared; no numerical qualification run"}, ensure_ascii=False))
