"""Reconstruct the exact V10 P worker, apply only the published PyAV 19 fix.

The builder is offline. It creates a fresh local package and a private normal-H
request for a separately supplied fresh runtime directory. It never dispatches,
installs, reads media, imports a model, or reuses an old request identity.
"""
import argparse
import ast
import base64
import copy
import hashlib
import json
from pathlib import Path, PurePosixPath

REF = "27025a1e2a3e6f0f7211a5a7e870290792e5ee85"
PREFIX = "experiments/multimodal_output_portfolio/control/continuation_20261217/"
RAW = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+REF+"/"+PREFIX
INPUTS = {
    "STAGING_CREATE_BUNDLE.json": (189194, "3030adab7eae3ed46a6232c38086ba2222337a5c32a22a16a3c8591ef1a73dc6"),
    "STAGING_MANIFEST.json": (3821, "31c8057249027d7c1e0277e1c752840c67d5fe9de416ab429b5fb8e67ddff19f"),
    "P_PROCESS.json": (2265, "db87b82b77d690823aa92d26583728c2f496668f1242d21a4b9ca1de83f6019b"),
}
ORIGINAL_CLOSURE = "6e6583cb625dc0e47dc6057a1ba44e8c569adc502d7b3003e0b80613f56b0cbc"
ORIGINAL_PREPARE = "e7127660ebcacf0269cb15bfc654613e4bfc4dab8bcf4348613bb1373bb036e3"
ORIGINAL_WINDOWS = "91c54659e75a8d8ecc4e5bd2c54dcf44202b2ab4a06ffe34fe6f05b7cafc7c35"
PATCHED_WINDOWS = "abab7d58aace1dd9906735620c7b22a5beecb873766bf6f6fbfcc325b359e6e0"


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())


def canonical(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()


def read_inputs(directory):
    values = {}
    for name, (size, sha) in INPUTS.items():
        path = directory/name
        if path.is_symlink():
            raise ValueError("Input source is a symlink")
        raw = path.read_bytes()
        if len(raw) != size or identity(raw)["sha256"] != sha:
            raise ValueError("Pinned V10 input differs: "+name)
        values[name] = json.loads(raw)
    return values


def restore(values):
    manifest = values["STAGING_MANIFEST.json"]
    pins = {PurePosixPath(row["path"]).name: row for row in manifest["files"]}
    if len(pins) != 11 or manifest["total_files"] != 11:
        raise ValueError("Expected all eleven original staged files")
    bundle = values["STAGING_CREATE_BUNDLE.json"]
    files = {}
    for item in [bundle["directory_creation"]]+bundle["remaining_create_only"]:
        request = item["request"]
        name = PurePosixPath(request["path"]).name
        if name in files or name not in pins:
            raise ValueError("Unexpected or repeated staged file")
        if item["tool"] == "h.text_editor" and request["command"] == "create":
            raw = request["content"].encode()
        elif item["tool"] == "h.binary_write" and request["expected_version"] == "absent":
            raw = base64.b64decode(request["data_base64"], validate=True)
        else:
            raise ValueError("Unexpected historical staging operation")
        if any(pins[name][key] != value for key, value in identity(raw).items()):
            raise ValueError("Original staged bytes differ: "+name)
        if name.endswith(".py"):
            compile(raw, name, "exec")
        files[name] = raw
    if set(files) != set(pins) or sum(map(len, files.values())) != manifest["total_bytes"]:
        raise ValueError("Incomplete original staging closure")
    return files, pins


def replace_assignments(text, replacements):
    """Change only the value spans of named top-level assignments."""
    lines = text.splitlines(keepends=True)
    offsets, count = [0], {}
    for line in lines:
        offsets.append(offsets[-1]+len(line))
    edits = []
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in replacements:
                value = node.value
                edits.append((offsets[value.lineno-1]+value.col_offset,
                              offsets[value.end_lineno-1]+value.end_col_offset, replacements[name]))
                count[name] = count.get(name, 0)+1
    if count != {name: 1 for name in replacements}:
        raise ValueError("Shim assignment shape differs")
    for start, end, value in sorted(edits, reverse=True):
        text = text[:start]+value+text[end:]
    compile(text, "p16_affinity_exec.py", "exec")
    return text


def build(input_dir, output, runtime_root, request_key):
    values = read_inputs(input_dir)
    files, pins = restore(values)
    root = PurePosixPath(runtime_root)
    if (not root.is_absolute() or ".." in root.parts or str(root) != runtime_root
            or "\0" in runtime_root or len(runtime_root) > 2048):
        raise ValueError("A canonical fresh absolute runtime directory is required")
    process = copy.deepcopy(values["P_PROCESS.json"])
    old_binding = json.loads(process["stdin"])
    old_base = PurePosixPath(old_binding["arguments"]["output-dir"]).parent
    if root == old_base or request_key == process["idempotency_key"] or not request_key:
        raise ValueError("Do not reuse a historical output or request identity")
    if (process["timeout_seconds"] != 600 or process["memory_max_bytes"] != 4294967296
            or process["cpu_quota_percent"] != 100 or old_binding["stage"] != "P"):
        raise ValueError("Historical P resource profile differs")
    if identity(files["prepare_epic16.py"])["sha256"] != ORIGINAL_PREPARE:
        raise ValueError("Expected the actual V10 prepare entry, not the older V2 entry")
    before = files["epic_media_windows.py"]
    old, new = b"for s in chosen.side_data]", b"for s in chosen.side_data[:]]"
    if identity(before)["sha256"] != ORIGINAL_WINDOWS or before.count(old) != 1:
        raise ValueError("Unexpected PyAV fix location")
    files["epic_media_windows.py"] = before.replace(old, new, 1)
    if identity(files["epic_media_windows.py"])["sha256"] != PATCHED_WINDOWS:
        raise ValueError("Published PyAV fix identity differs")
    if identity(files["SOURCE_MANIFEST.json"])["sha256"] != ORIGINAL_CLOSURE:
        raise ValueError("Expected the complete V10 source manifest")
    closure = json.loads(files["SOURCE_MANIFEST.json"])
    closure["sources"]["epic_media_windows.py"] = dict(
        identity(files["epic_media_windows.py"]), lines=len(files["epic_media_windows.py"].splitlines()))
    closure["revision"] = "v10-preparation-plus-published-pyav19-positional-slice-20261223"
    closure["predecessor_source_manifest_sha256"] = ORIGINAL_CLOSURE
    closure["new_candidate_scope"] = dict(
        original_V10_prepare_unchanged=True, media_algorithm_change="SideData positional enumeration only",
        full_P16_executed=False, E64_executed=False, training_executed=False,
        old_failed_P4_preserved=True, unknown_single_media_request_not_replayed=True)
    files["SOURCE_MANIFEST.json"] = canonical(closure)
    closure_sha = identity(files["SOURCE_MANIFEST.json"])["sha256"]
    shim_name = next(name for name in files if name.startswith("ndu-epic16-bank-affinity-exec-"))
    old_shim = files.pop(shim_name).decode()
    stages = next(ast.literal_eval(node.value) for node in ast.parse(old_shim).body
                  if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                  and node.targets[0].id == "STAGES")
    remote_shim = str(root/"p16_affinity_exec.py")
    shim = replace_assignments(old_shim, dict(BASE="Path("+repr(str(root))+")",
        SELF=repr(remote_shim), CLOSURE=repr(closure_sha), STAGES=repr({"P": stages["P"]}))).encode()
    binding = copy.deepcopy(old_binding)
    arguments = binding["arguments"]
    for name, filename in (("candidate-manifest", "EPIC_CANDIDATE16_MANIFEST.json"),
                           ("runtime-lock", "runtime_lock.original.json"),
                           ("assembly-status", "assembly_status.original.json")):
        arguments[name] = str(root/"source"/filename)
    arguments["output-dir"] = str(root/"media_01")
    arguments["source-manifest-sha256"] = closure_sha
    binding_raw = canonical(binding)
    process.update(args=["-I", "-S", "-B", "-u", remote_shim, identity(shim)["sha256"],
                         identity(binding_raw)["sha256"]], stdin=binding_raw.decode(), idempotency_key=request_key)
    output.mkdir(parents=True, exist_ok=False)
    source = output/"source"
    source.mkdir()
    for name, raw in files.items():
        (source/name).write_bytes(raw)
    (output/"p16_affinity_exec.py").write_bytes(shim)
    (output/"P_BINDING.private.json").write_bytes(binding_raw)
    request_raw = canonical(process)
    (output/"P_PROCESS.private.json").write_bytes(request_raw)
    receipt = dict(schema="hepta.ndu.p16-pyav19-candidate-build.v1", upstream_ref=REF,
        original_staging_files_verified=11, original_staging_bytes_verified=138057,
        fixed_input_sources={name: dict(bytes=size, sha256=sha,
            url=RAW+"epic16_P_v10_prepared/"+name) for name, (size, sha) in INPUTS.items()},
        candidate_source_sha256={name: identity(raw)["sha256"] for name, raw in sorted(files.items())},
        source_manifest_sha256=closure_sha, old_source_manifest_sha256=ORIGINAL_CLOSURE,
        shim_sha256=identity(shim)["sha256"], shim_changes=["BASE", "SELF", "CLOSURE", "STAGES=P only"],
        binding_sha256=identity(binding_raw)["sha256"], process_request_sha256=identity(request_raw)["sha256"],
        original_prepare_unchanged=True, windows_change_inserted_bytes=3,
        original_target_input_rules_unchanged=True, fresh_output_and_request_identity=True,
        profile=dict(outer_seconds=600, cooperative_seconds=576, memory_bytes=4294967296,
                     cpu_quota_percent=100, metadata_input_bytes=8388608,
                     preparation_output_bytes=4194304, preparation_output_files=152),
        new_candidate_dispatched=False, media_decoded=False, model_imported=False,
        current_environment_admitted=False, original_metadata_graph_rechecked_by_builder=False,
        private_binding_and_process_contain_runtime_paths=True)
    (output/"BUILD_RECEIPT.json").write_bytes(canonical(receipt))
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runtime-root", required=True)
    parser.add_argument("--request-key", required=True)
    args = parser.parse_args()
    result = build(args.input_dir, args.output, args.runtime_root, args.request_key)
    print(json.dumps(result, indent=2, allow_nan=False))
