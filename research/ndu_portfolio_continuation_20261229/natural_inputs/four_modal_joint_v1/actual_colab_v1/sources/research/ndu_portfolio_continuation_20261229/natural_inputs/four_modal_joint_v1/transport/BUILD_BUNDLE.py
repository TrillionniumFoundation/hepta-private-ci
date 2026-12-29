"""Assemble exact public source and private-input metadata; never import science."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import zlib

SCIENCE_ID = dict(bytes=9128, sha256="1f5b0bc7635cbaa351f1bd936c489d1938aebf114d2917446dfeb2a68c6fb8c5")
SUPERVISOR_ID = dict(bytes=7348, sha256="ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403")
PREFIX = "research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_joint_v1"
PUBLIC_RESULTS = [
    "QUALIFICATION.json", "FAILED.json", "NORMAL_RESULT.json", "RESULTS.partial.jsonl",
    "REJECTIONS.partial.jsonl", "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "ENTRY_RECEIPT.json",
    "crash.stdout.log", "crash.stderr.log", "resume.stdout.log", "resume.stderr.log",
    "crash/SOURCE_BEFORE.json", "crash/CRASH_BOUNDARY.json", "crash/CRASH_EXCEPTION_CONTEXT.json",
    "crash/FAILED.json", "resume/SOURCE_BEFORE.json", "resume/SOURCE_AFTER.json",
    "resume/ENTRY_RECEIPT.json", "resume/RESUME_RESULT.json", "resume/REJECTIONS.partial.jsonl",
    "resume/FAILED.json",
]


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def read_exact(path, expected=None, cap=131072):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= cap:
        raise ValueError("bounded regular existing input required: " + str(path))
    raw = path.read_bytes()
    if expected is not None and identity(raw) != expected:
        raise ValueError("existing source/input identity changed: " + str(path))
    return raw


def write_new(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError("output symlink")
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("existing candidate differs; version rather than overwrite")
    else:
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    return identity(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-root", type=Path, required=True)
    parser.add_argument("--transport-root", type=Path, required=True)
    parser.add_argument("--bundle-root", type=Path, required=True)
    args = parser.parse_args()
    transport = args.transport_root.resolve(strict=True)
    candidate = args.candidate_root.resolve(strict=True)
    bundle = args.bundle_root.resolve()
    if transport != Path(__file__).resolve().parent or bundle.exists():
        raise ValueError("exact authoring directory and new output required")
    frozen_raw = read_exact(candidate / "SOURCE_FREEZE_V1.json", SCIENCE_ID)
    scientific = json.loads(frozen_raw)
    if len(scientific["files"]) != 40:
        raise ValueError("the reviewed forty-file science identity is required")
    input_raw = read_exact(transport / "RUN_INPUTS_V1.json")
    declaration = json.loads(input_raw)
    if declaration["source_freeze"] != SCIENCE_ID or len(declaration["files"]) != 15:
        raise ValueError("source/input binding")
    private, observed = {}, []
    for row in declaration["files"]:
        name, group = row["basename"], row["input_group"]
        if Path(name).name != name or name in private or group not in ("old", "video"):
            raise ValueError("private input basename or group")
        expected = {key: row[key] for key in ("bytes", "sha256")}
        read_exact(row["path"], expected, 4 * 1024 * 1024)
        private[name] = dict(group=group, identity=expected)
        observed.append(dict(basename=name, path=row["path"], **expected))
    if sum(row["bytes"] for row in observed) != declaration["total_bytes"] or declaration["total_bytes"] != 1605515:
        raise ValueError("private input total differs")
    sources = {}
    def add(relative, raw):
        path = PurePosixPath(relative)
        if path.is_absolute() or ".." in path.parts or relative in sources:
            raise ValueError("source path contract")
        if path.suffix == ".py":
            ast.parse(raw)
        sources[relative] = dict(identity=identity(raw), compressed_b85=base64.b85encode(zlib.compress(raw, 9)).decode())
    for relative, expected in scientific["files"].items():
        add(relative, read_exact(candidate / "science_repo" / relative, expected))
    source_path = PREFIX + "/SOURCE_FREEZE_V1.json"
    add(source_path, frozen_raw)
    names = ("TRANSPORT_DRIVER.py", "PUBLIC_ENTRY_TEMPLATE.py", "completion_control_supervisor_v1.py",
             "TRANSPORT_PROTOCOL_V1_ZH.md", "RUN_INPUTS_V1.json", "BUILD_BUNDLE.py")
    transport_ids = {}
    for name in names:
        raw = read_exact(transport / name)
        transport_ids[name] = identity(raw)
        add(PREFIX + "/transport/" + name, raw)
    if transport_ids["completion_control_supervisor_v1.py"] != SUPERVISOR_ID:
        raise ValueError("unchanged qualified supervisor required")
    run = dict(schema="hepta.four-functional-joint-run-freeze.v1", source_freeze=dict(path=source_path, **SCIENCE_ID),
        private_inputs=private, input_declaration=identity(input_raw), public_result_paths=PUBLIC_RESULTS,
        transport_driver=transport_ids["TRANSPORT_DRIVER.py"],
        public_entry_template=transport_ids["PUBLIC_ENTRY_TEMPLATE.py"],
        supervisor=dict(path=PREFIX + "/transport/completion_control_supervisor_v1.py", **SUPERVISOR_ID),
        cgroup_policy="observe-report-do-not-infer-from-AS", science_launch_limit=1,
        scientific_execution_at_freeze=False, execution_requires_root_transport_review=True,
        resource_limits_set_only_in_dedicated_os_driver=True,
        scientific_limits=dict(maximum_affinity_cpus=2, minimum_affinity_cpus=1, torch_threads=2,
            interop_threads=1, per_process_as_bytes=2147483648, per_child_seconds=60,
            per_process_boundary_seconds=180, whole_scientific_tree_seconds=240),
        expected_intentional_child_exit=73, intentional_crash_has_no_source_after_or_entry_receipt=True,
        full_physical_paths=3, total_physical_cost=[14178816,84,1857,206064],
        native_invocations=0, training_updates=0)
    run_raw = encode(run)
    run_path = PREFIX + "/transport/RUN_FREEZE_V1.json"
    add(run_path, run_raw)
    if len(sources) != 48:
        raise ValueError("forty science plus eight transport/source-freeze items required")
    packet = dict(schema="hepta.four-functional-joint-transport-packet.v1", sources=sources,
        scientific_directory=PREFIX, source_freeze_path=source_path, source_freeze_identity=SCIENCE_ID,
        run_freeze_path=run_path, run_freeze_identity=identity(run_raw),
        supervisor_path=run["supervisor"]["path"], private_inputs=private, public_result_paths=PUBLIC_RESULTS)
    packet_raw = encode(packet)
    if len(packet_raw) > 1048576:
        raise ValueError("transport packet cap")
    driver_raw = read_exact(transport / "TRANSPORT_DRIVER.py")
    entry = read_exact(transport / "PUBLIC_ENTRY_TEMPLATE.py").decode()
    for key, value in dict(PACKET_B64=base64.b64encode(zlib.compress(packet_raw,9)).decode(),
            DRIVER_B64=base64.b64encode(zlib.compress(driver_raw,9)).decode(),
            PACKET_SHA256=identity(packet_raw)["sha256"], DRIVER_SHA256=identity(driver_raw)["sha256"]).items():
        token = "__" + key + "__"
        if entry.count(token) != 1:
            raise ValueError("entry substitution contract")
        entry = entry.replace(token, value)
    entry_raw = entry.encode()
    ast.parse(entry_raw)
    if len(entry_raw) > 256 * 1024:
        raise ValueError("formal public entry cap")
    private_manifest = dict(schema="hepta-private-input-manifest-v1",
        owning_task="ndu-four-functional-ca8ebade3ce1-v1", is_private=True,
        license_name=declaration["license_name"], total_bytes=declaration["total_bytes"], files=observed)
    manifest_raw = encode(private_manifest)
    bundle.mkdir(parents=True, mode=0o700)
    outputs = {}
    for name, raw in (("PACKET.json",packet_raw),("source.py",entry_raw),
                      ("RUN_FREEZE_V1.json",run_raw),("PRIVATE_INPUT_MANIFEST.json",manifest_raw)):
        outputs[name] = write_new(bundle / name, raw)
    bundle_freeze = dict(schema="hepta.four-functional-joint-bundle-freeze.v1",
        science_source_freeze=SCIENCE_ID, sources={key:value["identity"] for key,value in sources.items()},
        source_items=len(sources), private_input_count=15, private_input_bytes=1605515,
        inputs=private, outputs=outputs, model_calls=0, native_calls=0, candidate_imports=0, training_updates=0)
    outputs["SOURCE_FREEZE.json"] = write_new(bundle / "SOURCE_FREEZE.json", encode(bundle_freeze))
    summary = dict(schema="hepta.four-functional-joint-bundle-candidate.v1",
        status="SOURCE_ONLY_PENDING_TRANSPORT_REVIEW", path=str(bundle), outputs=outputs,
        science_source_files=40, packet_source_files=len(sources), private_files=15,
        private_bytes=1605515, public_result_paths=len(PUBLIC_RESULTS), no_scientific_execution=True)
    write_new(bundle / "CANDIDATE.json", encode(summary))
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
