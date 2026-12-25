"""Admit complete retained inputs and native output files before comparison."""
import json
from pathlib import Path
import numpy as np
from replay_inputs import COUNT, PANELS, identity, load_originals, pins, request_bytes


def admit_files(root, digest):
    raw = (root/"FILE_MANIFEST.json").read_bytes()
    if identity(raw)["sha256"] != digest:
        raise ValueError("Externally supplied complete file manifest differs")
    manifest = json.loads(raw)
    expected_names = set(manifest["files"]) | {"FILE_MANIFEST.json"}
    actual_names = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual_names != expected_names:
        raise ValueError("Complete package file extent differs")
    for name, expected in manifest["files"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or (root/path).is_symlink():
            raise ValueError("Nonlocal package entry")
        if identity((root/path).read_bytes()) != expected:
            raise ValueError("Package member identity differs: "+name)
    return manifest


def admit(args, source_sha):
    declared = pins()
    preparation = json.loads((args.prepared/"PREPARATION.json").read_bytes())
    if preparation["source_manifest_sha256"] != source_sha:
        raise ValueError("Preparation used another prospective source")
    package = args.prepared/"native_package"
    manifest = admit_files(package, preparation["package_file_manifest"]["sha256"])
    payload = json.loads((package/"PAYLOAD.json").read_bytes())
    expected = [(row, mode) for row in range(COUNT) for mode in (0, 1)]
    if (payload["binary_sha256"] != declared["native_binary_sha256"]
            or payload["replay_source_manifest_sha256"] != source_sha
            or payload["models"] != declared["models"]
            or payload["source_freeze_commit"] != preparation["source_freeze_commit"]
            or payload["panel_order"] != list(PANELS) or payload["planned_native_calls"] != 1024
            or [(r["row"], r["mode"]) for r in payload["requests"]] != expected):
        raise ValueError("Prospective payload matrix differs")
    if identity((package/"PAYLOAD.json").read_bytes())["sha256"] != manifest["payload_sha256"]:
        raise ValueError("Payload descriptor identity differs")
    inputs, history, provenance = load_originals(args.validation_archive)
    reference_raw = (args.prepared/"reference_inputs.npz").read_bytes()
    if identity(reference_raw) != preparation["reference_inputs"]:
        raise ValueError("Recovered reference input file changed")
    with np.load(args.prepared/"reference_inputs.npz", allow_pickle=False) as arrays:
        if set(arrays.files) != set(inputs):
            raise ValueError("Extra reference input arrays")
        for name, expected_value in inputs.items():
            actual = arrays[name]
            if (actual.shape != expected_value.shape or actual.dtype != expected_value.dtype
                    or actual.tobytes() != expected_value.tobytes()):
                raise ValueError("Reference input words differ from exact original recovery")
    if len(provenance) != 1024:
        raise ValueError("Incomplete original PNG provenance")
    for item in payload["requests"]:
        raw = (package/item["path"]).read_bytes()
        if (raw != request_bytes(inputs, item["row"], item["mode"])
                or identity(raw) != {k: item[k] for k in ("bytes", "sha256")}
                or item["index"] != int(inputs["indices"][item["row"]])):
            raise ValueError("Prepared request is not the retained observation and common uniforms")
    native_manifest = admit_files(args.native, args.native_manifest_sha256)
    native = json.loads((args.native/"RUN.json").read_bytes())
    if (native["status"] != "passed" or native["completed_cases"] != 1024
            or native["binary_sha256"] != declared["native_binary_sha256"]
            or native["source_freeze_commit"] != payload["source_freeze_commit"]
            or native["source_manifest_sha256"] != source_sha
            or native["package_file_manifest_sha256"] != preparation["package_file_manifest"]["sha256"]
            or native["payload_sha256"] != manifest["payload_sha256"]
            or any(native[k] != 0 for k in ("new_builds", "unit_test_runs", "optimizer_updates"))
            or native["candidate_selection"] is not False):
        raise ValueError("Native execution scope differs or was incomplete")
    rows = native["executions"]
    expected_order = [(panel, i, m) for panel in PANELS for i, m in expected]
    if [(r["panel"], r["row"], r["mode"]) for r in rows] != expected_order:
        raise ValueError("Incomplete native execution matrix")
    jsonl = [json.loads(row) for row in (args.native/"EXECUTIONS.jsonl").read_bytes().splitlines()]
    if jsonl != rows:
        raise ValueError("Durable native per-case journal differs")
    for row in rows:
        request = payload["requests"][2*row["row"]+row["mode"]]
        stem = f"{row['panel']}/case{row['row']:03d}_mode{row['mode']}"
        if (row["exit_code"] != 0 or row["timed_out"] is not False
                or row["index"] != request["index"] or row["request_sha256"] != request["sha256"]
                or native_manifest["files"][stem+".stdout.json"] != row["stdout"]
                or native_manifest["files"][stem+".stderr.txt"] != row["stderr"]):
            raise ValueError("Native per-case execution provenance differs")
    return preparation, payload, native, inputs, history
