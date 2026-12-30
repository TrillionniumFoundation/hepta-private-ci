"""Assemble exact public source and private-input metadata; never import science."""
import argparse
import ast
import base64
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import zlib

SCIENCE_ID = dict(bytes=13110, sha256="a576d2ce9adf34d2b9163000f6be0262c7cc5df5e675b3aaa7cb9b327cb9fb7a")
SUPERVISOR_ID = dict(bytes=7348, sha256="ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403")
PREFIX = "research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_tail_calls4_v1"
PUBLIC_RESULTS = [
    "QUALIFICATION.json",
    "FAILED.json",
    "NORMAL_RESULT.json",
    "RESULTS.partial.jsonl",
    "SOURCE_BEFORE.json",
    "SOURCE_AFTER.json",
    "PREREQUISITES_BEFORE.json",
    "ENTRY_RECEIPT.json",
    "PLANNED_PATH.json",
    "CRASH_PROCESS_RECEIPT.json",
    "RESUME_PROCESS_RECEIPT.json",
    "FAILED_SETUP_OBSERVED.json",
    "FAILED_SETUP_RESULT.json",
    "crash.stdout.log",
    "crash.stderr.log",
    "resume.stdout.log",
    "resume.stderr.log",
    "crash/SOURCE_BEFORE.json",
    "crash/PREREQUISITES_BEFORE.json",
    "crash/PLANNED_PATH.json",
    "crash/CRASH_BOUNDARY.json",
    "crash/CRASH_EXCEPTION_CONTEXT.json",
    "crash/FAILED.json",
    "resume/SOURCE_BEFORE.json",
    "resume/SOURCE_AFTER.json",
    "resume/PREREQUISITES_BEFORE.json",
    "resume/ENTRY_RECEIPT.json",
    "resume/RESUME_RESULT.json",
    "resume/RESULTS.partial.jsonl",
    "resume/FAILED.json",
    "native_normal/input.tsv",
    "native_normal/stdout.tsv",
    "native_normal/stderr.log",
    "native_normal/NATIVE_RECEIPT.json",
    "crash/native/input.tsv",
    "crash/native/stdout.tsv",
    "crash/native/stderr.log",
    "crash/native/NATIVE_RECEIPT.json",
    "native_failed/input.tsv",
    "native_failed/stdout.tsv",
    "native_failed/stderr.log",
    "native_failed/NATIVE_RECEIPT.json"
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
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    config_raw = read_exact(args.config)
    config = json.loads(config_raw)
    transport = Path(config["transport_root"]).resolve(strict=True)
    candidate = Path(config["scientific_source_freeze"]["path"]).parent.resolve(strict=True)
    bundle = Path(config["bundle_root"])
    output = Path(config["output_root"])
    os.umask(0o077)
    if transport != Path(__file__).resolve().parent or bundle.exists() or output.exists() or not output.is_absolute():
        raise ValueError("exact authoring directory and new output required")
    frozen_raw = read_exact(candidate / "SOURCE_FREEZE_V1.json", SCIENCE_ID)
    scientific = json.loads(frozen_raw)
    if len(scientific["files"]) != 57:
        raise ValueError("the reviewed fifty-seven-file science identity is required")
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
    location_row = config["source_locations"]
    locations_raw = read_exact(location_row["path"], {k:location_row[k] for k in ("bytes","sha256")})
    locations = json.loads(locations_raw)["files"]
    if set(locations) != set(scientific["files"]):
        raise ValueError("fifty-seven source locations differ")
    actual_row = config["original_actual_dependencies"]
    actual_raw = read_exact(actual_row["path"], {k:actual_row[k] for k in ("bytes","sha256")})
    if actual_row["sha256"]!="01eb8452da59f16fc3c5a34564f5a20795406c6098eaa798da5e464871865965":
        raise ValueError("reviewed actual seven-input identity")
    actual = json.loads(actual_raw)
    required = {"native_binary","native_source_freeze","native_qualification","native_seal",
                "functional_source_freeze","functional_qualification","functional_run_receipt"}
    if (set(actual["files"])!=required or actual["status"]!="actual_dependencies_frozen"
            or actual["files"]["native_binary"]!=config["required_actual_native_binary"]):
        raise ValueError("qualified macro binary and all seven prerequisite artifacts required")
    execution, prereqs, prerequisite_originals = copy.deepcopy(actual),{},[]
    for key,row in actual["files"].items():
        expected = {k:row[k] for k in ("bytes","sha256")}
        read_exact(row["path"],expected,32*1024*1024 if key=="native_binary" else 2*1024*1024)
        basename = "prereq_"+key
        prereqs[key] = dict(basename=basename,identity=expected)
        prerequisite_originals.append(dict(basename=basename,path=row["path"],**expected))
        execution["files"][key]["path"] = str(output/"four_modal_ndu_tail_calls4_work"/"prerequisites"/key)
    execution_raw = encode(execution)
    revision_raw = encode(dict(schema="hepta.four-ndu-prerequisite-path-revision.v1",
        original_manifest=actual_row,execution_manifest=identity(execution_raw),
        old_paths={k:v["path"] for k,v in actual["files"].items()},
        new_paths={k:v["path"] for k,v in execution["files"].items()},
        exact_bytes_and_native_identity_unchanged=True,
        change="only absolute paths point to isolated exact-byte copies",model_or_native_calls=0))
    sources = {}
    def add(relative, raw):
        path = PurePosixPath(relative)
        if path.is_absolute() or ".." in path.parts or relative in sources:
            raise ValueError("source path contract")
        if path.suffix == ".py":
            ast.parse(raw)
        sources[relative] = dict(identity=identity(raw), compressed_b85=base64.b85encode(zlib.compress(raw, 9)).decode())
    for relative, expected in scientific["files"].items():
        add(relative, read_exact(locations[relative], expected))
    source_path = PREFIX + "/SOURCE_FREEZE_V1.json"
    add(source_path, frozen_raw)
    actual_path = PREFIX+"/transport/ACTUAL_DEPENDENCIES_ORIGINAL_V1.json"
    execution_path = PREFIX+"/transport/ACTUAL_DEPENDENCIES_EXECUTION_V1.json"
    add(actual_path,actual_raw); add(execution_path,execution_raw)
    add(PREFIX+"/transport/ACTUAL_DEPENDENCY_PATH_REVISION_V1.json",revision_raw)
    add(PREFIX+"/transport/SOURCE_LOCATIONS_ORIGINAL_V1.json",locations_raw)
    route_evidence = {}
    for name,row in config["route_evidence"].items():
        relative = PREFIX+"/transport/routing/"+name
        raw = read_exact(row["path"],{k:row[k] for k in ("bytes","sha256")})
        add(relative,raw); route_evidence[name] = dict(path=relative,**identity(raw))
    names = ("TRANSPORT_DRIVER.py", "PUBLIC_ENTRY_TEMPLATE.py", "completion_control_supervisor_v1.py",
             "TRANSPORT_PROTOCOL_V1_ZH.md", "RUN_INPUTS_V1.json", "BUILD_BUNDLE.py", "BUILD_CONFIG_V1.json")
    transport_ids = {}
    for name in names:
        raw = read_exact(transport / name)
        transport_ids[name] = identity(raw)
        add(PREFIX + "/transport/" + name, raw)
    if transport_ids["completion_control_supervisor_v1.py"] != SUPERVISOR_ID:
        raise ValueError("unchanged qualified supervisor required")
    run = dict(schema="hepta.four-modal-ndu-tail-calls4-run-freeze.v1", source_freeze=dict(path=source_path, **SCIENCE_ID),
        private_inputs=private, input_declaration=identity(input_raw), public_result_paths=PUBLIC_RESULTS,
        prerequisite_inputs=prereqs,output_root=str(output),
        original_dependency_manifest=dict(path=actual_path,**identity(actual_raw)),
        execution_dependency_manifest=dict(path=execution_path,**identity(execution_raw)),
        dependency_path_revision=identity(revision_raw),route_evidence=route_evidence,
        transport_driver=transport_ids["TRANSPORT_DRIVER.py"],
        public_entry_template=transport_ids["PUBLIC_ENTRY_TEMPLATE.py"],
        supervisor=dict(path=PREFIX + "/transport/completion_control_supervisor_v1.py", **SUPERVISOR_ID),
        cgroup_policy="require-actual-exact-two-gib-whole-tree", science_launch_limit=1,
        scientific_execution_at_freeze=False, execution_requires_root_transport_review=True,
        resource_limits_set_only_in_dedicated_os_driver=True,
        scientific_limits=dict(maximum_affinity_cpus=2, minimum_affinity_cpus=1, torch_threads=2,
            interop_threads=1, per_process_as_bytes=2147483648, required_actual_whole_tree_cgroup_bytes=2147483648,
            native_kernel_seconds=30,native_work_units=10000000,native_external_seconds=45,per_child_seconds=60,
            per_process_boundary_seconds=180, whole_scientific_tree_seconds=240),
        expected_intentional_child_exit=75, intentional_crash_has_no_source_after_or_entry_receipt=True,
        actual_model_paths=2,successful_native_invocations=2,charged_failed_native_invocations=1,
        native_invocations=3,training_updates=0,tail_recovery_required_for_success=True,
        expected_rejections=20,expected_restored_waits=31,expected_owner_operations=45,request_neural_call_budget=4,
        formal_private_profile_admission_not_claimed=True)
    run_raw = encode(run)
    run_path = PREFIX + "/transport/RUN_FREEZE_V1.json"
    add(run_path, run_raw)
    if len(sources) != 72:
        raise ValueError("fifty-seven science plus fifteen transport/source-freeze items required")
    packet = dict(schema="hepta.four-modal-ndu-tail-calls4-transport-packet.v1", sources=sources,
        scientific_directory=PREFIX, source_freeze_path=source_path, source_freeze_identity=SCIENCE_ID,
        run_freeze_path=run_path, run_freeze_identity=identity(run_raw),
        supervisor_path=run["supervisor"]["path"], private_inputs=private, public_result_paths=PUBLIC_RESULTS,
        prerequisite_inputs=prereqs,output_root=str(output),
        execution_dependency_manifest_path=execution_path,execution_dependency_manifest_identity=identity(execution_raw))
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
    if len(entry_raw) > 512 * 1024:
        raise ValueError("explicit ROG 512-KiB source entry cap")
    bundle.mkdir(parents=True, mode=0o700)
    flat = bundle/"private_inputs"; flat.mkdir(mode=0o700)
    all_inputs = observed+prerequisite_originals
    for row in all_inputs:
        expected = {k:row[k] for k in ("bytes","sha256")}
        raw = read_exact(row["path"],expected,32*1024*1024)
        write_new(flat/row["basename"],raw)
        os.chmod(flat/row["basename"],0o500 if row["basename"]=="prereq_native_binary" else 0o400)
    index = dict(schema="hepta.four-ndu-isolated-input-index.v1",input_root=str(flat),
        model_inputs=15,prerequisite_inputs=7,total_bytes=sum(row["bytes"] for row in all_inputs),
        files={row["basename"]:dict(path=str(flat/row["basename"]),original_path=row["path"],
            **{k:row[k] for k in ("bytes","sha256")}) for row in all_inputs},
        copied_only_no_native_or_model_execution=True)
    private_manifest = dict(schema="hepta-private-input-manifest-v1",
        owning_task="ndu-calls4-ca8ebade3ce1-v1",is_private=True,
        license_name=declaration["license_name"],total_bytes=index["total_bytes"],
        files=[dict(name=row["basename"],path=str(flat/row["basename"]),
            **{k:row[k] for k in ("bytes","sha256")}) for row in all_inputs])
    manifest_raw = encode(private_manifest)
    outputs = {}
    for name, raw in (("PACKET.json",packet_raw),("source.py",entry_raw),
                      ("RUN_FREEZE_V1.json",run_raw),("UNSUBMITTED_PRIVATE_INPUT_MANIFEST.json",manifest_raw),
                      ("ACTUAL_DEPENDENCIES_ORIGINAL_V1.json",actual_raw),
                      ("ACTUAL_DEPENDENCIES_EXECUTION_V1.json",execution_raw),
                      ("ACTUAL_DEPENDENCY_PATH_REVISION_V1.json",revision_raw),
                      ("ISOLATED_INPUT_INDEX.json",encode(index))):
        outputs[name] = write_new(bundle / name, raw)
    bundle_freeze = dict(schema="hepta.four-modal-ndu-tail-calls4-bundle-freeze.v1",
        science_source_freeze=SCIENCE_ID, sources={key:value["identity"] for key,value in sources.items()},
        source_items=len(sources), private_input_count=15, private_input_bytes=1605515,
        inputs=private,prerequisite_inputs=prereqs,original_actual_dependencies=identity(actual_raw),
        native_identity=actual["native_identity"],outputs=outputs,model_calls=0,native_calls=0,
        candidate_imports=0,training_updates=0)
    outputs["SOURCE_FREEZE.json"] = write_new(bundle / "SOURCE_FREEZE.json", encode(bundle_freeze))
    summary = dict(schema="hepta.four-modal-ndu-tail-calls4-bundle-candidate.v1",
        status="SOURCE_ONLY_PENDING_TRANSPORT_REVIEW", path=str(bundle), outputs=outputs,
        science_source_files=57, packet_source_files=len(sources), private_files=15,prerequisite_files=7,
        total_input_bytes=index["total_bytes"],output_root=str(output),
        formal_cloud_admission_not_attempted=True,native_exceeds_formal_private_caps=True,
        private_bytes=1605515, public_result_paths=len(PUBLIC_RESULTS), no_scientific_execution=True)
    write_new(bundle / "CANDIDATE.json", encode(summary))
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
