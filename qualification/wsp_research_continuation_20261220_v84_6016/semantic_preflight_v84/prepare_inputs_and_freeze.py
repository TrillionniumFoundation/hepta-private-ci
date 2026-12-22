"""SOURCE/RAW-BYTE PREPARATION ONLY. Never import or run the preflight worker."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
WORKSPACE = Path("/workspace/scratch/601614ff46a5")
V82 = WORKSPACE / "neuron_full_tap_execution_v82"
V83 = WORKSPACE / "neuron_semantic_augmented155_source_v83"
ARCHIVE = WORKSPACE / "neuron_semantic_main_delta_v73/full18545_input_slot_mapping_v80/recovered_preparation/Hepta_Q147_Exact_Opposed_Diagnostic_Frozen_Preparation_20261221.private.zip"
ORIGINAL_PARAMETERS = WORKSPACE / "wsp_v57_recovery/anchor_source_recovery_v1/exact_contract_metadata/SHARED_PARAMETERS.f64le"
PYTHON = Path("/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12")
TIMEOUT = Path("/usr/bin/timeout")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_pin(path):
    return {"path": str(path.resolve(strict=True)), **pin(path.read_bytes())}


def save(name, raw):
    path = ROOT / name
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    need(path.read_bytes() == raw, "create-only exact readback")
    return file_pin(path)


def emit(name, value):
    return save(name, (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                                  separators=(",", ":")) + "\n").encode())


def main():
    need(not (ROOT / "actual").exists(), "no scientific actual outputs")
    archive = ARCHIVE.read_bytes()
    need(pin(archive) == {"bytes": 7448981, "sha256": "6244df490305fd8d4dfa388a32414fcf933e9daf807191217d1f1a683b1fee54"}, "frozen preparation archive")
    members = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for role, name in {
            "directed_domain": "original/input/scientific/ORIGINAL_DOMAIN_000.jsonl",
            "directed_domain_result": "original/input/scientific/ORIGINAL_DOMAIN_RESULT.json",
            "non_Q_identity": "original/input/scientific/PRE_SOLVER_NON_Q_IDENTITY.json",
            "common_rest": "original/input/common/COMMON_REST.zip"}.items():
            members[role] = {"member": name, "raw": z.read(name)}
    rest = members["common_rest"]["raw"]
    need(pin(rest) == {"bytes": 2940015, "sha256": "2e4589999abd36797794f11bba39407f42c5dd5974da5ddfad61290fc9875025"}, "nested original COMMON rest")
    with zipfile.ZipFile(io.BytesIO(rest)) as z:
        codec_raw = z.read("CODEC_MANIFEST.json")
        encoded = z.read("encoded/SHARED_PARAMETERS.f64le.byteplanes8")
    need(pin(encoded) == {"bytes": 5488, "sha256": "4f89bfa88398b46ebbf4905f11244b325326f9aa1e890e72bead27c741f46d40"}, "frozen encoded parameters")
    # Pure byte permutation: there is no IEEE decode, Fraction, norm or domain test here.
    restored = bytearray(5488)
    for plane in range(8):
        restored[plane::8] = encoded[plane * 686:(plane + 1) * 686]
    params = ORIGINAL_PARAMETERS.read_bytes()
    need(bytes(restored) == params and pin(params) == {"bytes": 5488,
         "sha256": "03df48130e871f380525541268c41399b3fb9f3b1df64916063902b40e3dbe4a"},
         "existing raw parameters exactly match retained byteplane provenance")
    need(len(members["directed_domain"]["raw"].splitlines()) == 147, "147 source records, not evaluated")
    original_inputs = {"parameters": {"path": str(ORIGINAL_PARAMETERS), **pin(params)}}
    inputs = {"parameters": save("SHARED_PARAMETERS.f64le", params)}
    for role, name in (("directed_domain", "ORIGINAL_DOMAIN_000.jsonl"),
                       ("directed_domain_result", "ORIGINAL_DOMAIN_RESULT.json"),
                       ("non_Q_identity", "PRE_SOLVER_NON_Q_IDENTITY.json")):
        raw = members[role]["raw"]
        inputs[role] = save(name, raw)
        original_inputs[role] = {"archive_member": members[role]["member"], **pin(raw)}
    for role, source, name in (
        ("common_report", WORKSPACE / "neuron_semantic_main_delta_v73/full18545_input_slot_mapping_v80/metadata_originals/COMMON_COMPILE_RESULT.json", "COMMON_COMPILE_RESULT.json"),
        ("original_LP_result", V83 / "reviewed_originals/RESULT.json", "ORIGINAL_LP_RESULT.json")):
        inputs[role] = save(name, source.read_bytes()); original_inputs[role] = file_pin(source)
    preparation = emit("INPUT_PROVENANCE_FROZEN.private.json", {
        "schema": "r3-preflight-raw-byte-preparation-v84", "archive": file_pin(ARCHIVE),
        "nested_COMMON_rest": {"member": members["common_rest"]["member"], **pin(rest)},
        "codec_manifest": pin(codec_raw), "encoded_parameters": pin(encoded),
        "raw_byte_transposition_count": 5488, "existing_raw_parameter_identity_confirmed": True,
        "original_inputs": original_inputs, "prepared_inputs": inputs,
        "model_archive_opened_or_decompressed": False, "weight_numeric_decodes": 0,
        "three_scientific_predicates_evaluated": 0, "workspace_full_temp_fallback": True})
    source = ROOT / "preflight_once.py"
    tree = ast.parse(source.read_text(), filename=str(source))
    literals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ("KEY", "LIMITS", "OUTPUT_NAMES"):
                # LIMITS has fixed integer left shifts: evaluate only this closed AST grammar.
                def scalar(n):
                    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.LShift):
                        return scalar(n.left) << scalar(n.right)
                    if isinstance(n, ast.Dict):
                        return {scalar(k): scalar(v) for k, v in zip(n.keys, n.values)}
                    if isinstance(n, (ast.Tuple, ast.List)):
                        return [scalar(v) for v in n.elts]
                    return ast.literal_eval(n)
                literals[node.targets[0].id] = scalar(node.value)
    need(set(literals) == {"KEY", "LIMITS", "OUTPUT_NAMES"}, "three closed control literals")
    sources = [file_pin(p) for p in (source, ROOT / "prepare_inputs_and_freeze.py",
                                   V82 / "output_sink.py", V82 / "runtime_inventory.py")]
    provenance = [file_pin(p) for p in (ROOT / "PROTOCOL_ZH.md",
        V83 / "AUGMENTED_CONSTRAINT_SPEC_ZH.md", V83 / "ROOT_STORAGE_FAMILY_CORRECTION.json",
        V83 / "reviewed_originals/load_shared_problem.py",
        V83 / "reviewed_originals/directed_outer_box.py", V83 / "reviewed_originals/run_lp.py")]
    provenance.append(preparation)
    need(provenance[1]["bytes"] == 10498 and provenance[1]["sha256"] ==
         "5245edcf105afacfdb12c23360cba36799a3db97a97844f234699997a2b7f05e", "corrected F_keep/F_round spec")
    runtime_profile = file_pin(V82 / "RUNTIME_PROFILE_FROZEN.private.json")
    need(runtime_profile["sha256"] == "8757b5f667110548526415dbeab025d0f4310867fc5fa89267f39d19e3e09772", "inherited actual runtime profile")
    interpreter, timeout = file_pin(PYTHON), file_pin(TIMEOUT)
    need(interpreter["sha256"] == "ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796" and
         timeout["sha256"] == "6ca1891dfc0b05d7680770c2884c0391b92467c7bb6500a5c84677e6481739f1", "fixed execution image and outer deadline")
    request = emit("REQUEST_FROZEN.json", {"schema": "q147-r3-word-preflight-request-v84",
        "key": literals["KEY"], "limits": literals["LIMITS"], "input_roles": list(inputs),
        "inputs": inputs, "input_provenance": preparation,
        "sources": sources, "provenance": provenance, "interpreter": interpreter,
        "inherited_runtime_profile": runtime_profile, "output_root": str(ROOT / "actual"),
        "output_names": literals["OUTPUT_NAMES"], "no_auto_retry": True})
    argv = [str(TIMEOUT), "--signal=TERM", "--kill-after=1s", "10s", str(PYTHON),
            "-I", "-S", "-B", str(source), request["path"]]
    execution = emit("EXECUTION_REQUEST_FROZEN.json", {"argv": argv, "cwd": str(ROOT),
        "outer_supervisor": timeout, "request": request, "single_execution": True,
        "no_auto_retry": True, "status": "not executed; pending root full-source review"})
    manifest = emit("SOURCE_FREEZE.json", {"schema": "r3-preflight-source-freeze-v84",
        "science_has_not_executed": True, "actual_directory_absent": not (ROOT / "actual").exists(),
        "request": request, "execution_request": execution, "sources": sources,
        "provenance": provenance, "input_preparation": preparation,
        "prepared_inputs": inputs, "inherited_runtime_profile": runtime_profile,
        "new_metadata_execution": False, "worker_AST_syntax_checked_without_execution": True})
    print(json.dumps({"source_freeze": manifest, "request": request,
                      "execution_request": execution, "weight_numeric_decodes": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
