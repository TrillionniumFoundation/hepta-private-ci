"""Pure-stdlib immutable shared-capture packaging; never executes the scientific payload."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import zlib

C = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
SCIENCE = C/"shared_capture_joint_source_v1"
TARGET = C/"execution/shared_capture_joint_bundle_v1"
INPUT_ROOT = C.parent/"private-inputs/shared-capture-20261229-v1"
PACKAGE = "research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1"
META = {
    "SOURCE_FREEZE_V1.json": (SCIENCE/"SOURCE_FREEZE_V1.json", 9073, "71fdcdf9fd2271e6bd8c0810cb8403aa2dc44fef4bf56eb6bf3cd552eea63ec9"),
    "SOURCE_LOCATIONS_V1.json": (SCIENCE/"SOURCE_LOCATIONS_V1.json", 19380, "779106be3b47db6bba203f752c36324ab951dcce877344eff6d99e936b6805a5"),
    "QUALIFICATION_CANDIDATE_V1.json": (SCIENCE/"QUALIFICATION_CANDIDATE_V1.json", 3738, "ba9c0387edc64ea274400b993b30ae0be50aaa5ea4f25df29ea7c937e05b8d2b"),
    "PREPARE_RECEIPT.json": (INPUT_ROOT/"PREPARE_RECEIPT.json", 5821, "db356c6337f9eb706970afef5701802cb39c90de518cfc137d9b689e6ebe85f2"),
    "PREPARE_RUN_RECEIPT.json": (C/"execution/shared_capture_inputs_prepare_v1/RUN_RECEIPT.json", 29909, "626fa4b5f6161611edbc296b751e717bee3047427a18f4ee0a8f469ca7a34fe7"),
}
COUNTS = dict(full_physical_paths=3, combined_physical_work=dict(dense_macs=7518720, neural_calls=30, events=1428),
    original_logical_outputs_across_three_paths=156864, rejection_count=20,
    context_validation_raw_view_reads=2, source_generation_raw_view_loads=6,
    native_invocations=0, training_updates=0, global_rng_unchanged=True, parameters_unchanged=True,
    model_payloads_bitwise_equal=dict(image=True, video=True), semantic_controller_equal=True,
    emitted_suffix_bitwise_equal=True, accounting_equal=True,
    common_source_derived_context=True, independent_sensor_pair=False, same_time_output_claim=False,
    common_four_modal_semantic_context_claim=False, shared_semantic_training_claim=False,
    ndu_optimality_claim=False, original_quality_results_unchanged=True, external_delivery_acknowledged=False)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def safe(name):
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts or str(path) != name:
        raise ValueError("canonical relative path")
    return path


def exact(path, expected, maximum=4*1024*1024):
    path = Path(path)
    if (path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1
            or path.stat().st_size != expected["bytes"] or not 0 <= expected["bytes"] <= maximum):
        raise ValueError("bounded unique exact source "+str(path))
    raw = path.read_bytes()
    if identity(raw) != expected:
        raise ValueError("source identity "+str(path))
    return raw


def write(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport-freeze-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    if TARGET.exists():
        raise ValueError("new source-only bundle directory required")
    frozen = (root/"TRANSPORT_SOURCE_FREEZE_V1.json").read_bytes()
    if hashlib.sha256(frozen).hexdigest() != args.transport_freeze_sha256:
        raise ValueError("transport source freeze")
    transport = json.loads(frozen)
    members, originals = {}, {}
    for row in transport["files"]:
        name = row["relative_path"]
        safe(name)
        expected = {k: row[k] for k in ("bytes", "sha256")}
        raw = exact(root/name, expected)
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
        members["transport/"+name] = raw
        originals[str(root/name)] = expected
    members["metadata/TRANSPORT_SOURCE_FREEZE_V1.json"] = frozen
    for name, (path, size, sha) in META.items():
        expected = dict(bytes=size, sha256=sha)
        members["metadata/"+name] = exact(path, expected)
        originals[str(path)] = expected
    scientific = json.loads(members["metadata/SOURCE_FREEZE_V1.json"])
    canonical = scientific["files"]
    locations = json.loads(members["metadata/SOURCE_LOCATIONS_V1.json"])["files"]
    if (scientific["schema"] != "hepta.shared-capture-qualified-source-freeze.v1"
            or len(canonical) != 41 or len(locations) != 41):
        raise ValueError("exact forty-one scientific sources")
    parsed, seen = 0, set()
    for row in locations:
        name = row["relative_path"]
        safe(name)
        expected = {k: row[k] for k in ("bytes", "sha256")}
        if name in seen or canonical[name] != expected:
            raise ValueError("unique source-location identity")
        seen.add(name)
        raw = exact(row["source_path"], expected, 256*1024)
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
            parsed += 1
        members["science_repo/"+name] = raw
        originals[row["source_path"]] = expected
    if seen != set(canonical):
        raise ValueError("complete canonical source mapping")
    inputs_document = json.loads(members["transport/INPUT_IDENTITIES_V1.json"])
    declarations = inputs_document["files"]
    input_raw, input_ids = {}, {}
    for row in declarations:
        name = row["name"]
        if Path(name).name != name or name in input_raw:
            raise ValueError("unique flat input basename")
        expected = {k: row[k] for k in ("bytes", "sha256")}
        input_raw[name] = exact(row["path"], expected)
        input_ids[name] = expected
        originals[row["path"]] = expected
    if len(declarations) != 11 or sum(map(len, input_raw.values())) != 346030:
        raise ValueError("fixed eleven-input byte budget")
    prepared = json.loads(input_raw["INPUT_MANIFEST.json"])
    if (input_ids["INPUT_MANIFEST.json"] != dict(bytes=2427, sha256="65b7b290feb3e7182060a57a49b0410b39447afb961759977a699a8a02ac74b8")
            or prepared["files"] != {k: v for k, v in input_ids.items() if k != "INPUT_MANIFEST.json"}):
        raise ValueError("prepared exact input declarations")
    for name, raw in members.items():
        safe(name)
        if len(raw) > 256*1024:
            raise ValueError("bounded public source member")
    if sum(map(len, members.values())) > 2*1024*1024:
        raise ValueError("public source total cap")
    payload = {name: dict(identity=identity(raw),
        compressed_b85=base64.b85encode(zlib.compress(raw, 9)).decode("ascii")) for name, raw in sorted(members.items())}
    packet = dict(schema="hepta.shared-capture-transport-packet.v1", source_count=len(payload), sources=payload,
        scientific_freeze_path="metadata/SOURCE_FREEZE_V1.json",
        scientific_freeze_identity=identity(members["metadata/SOURCE_FREEZE_V1.json"]),
        input_manifest_sha256=input_ids["INPUT_MANIFEST.json"]["sha256"], private_inputs=input_ids,
        rog_private_input_directory=str(TARGET/"private_inputs"), expected_report_counts=COUNTS)
    packet_raw = encode(packet)
    template = members["transport/PUBLIC_ENTRY_TEMPLATE.py"].decode()
    substitutions = dict(DRIVER_B64=base64.b64encode(members["transport/TRANSPORT_DRIVER.py"]).decode(),
        HELPER_B64=base64.b64encode(members["transport/transport_io.py"]).decode(),
        PACKET_B85=base64.b85encode(zlib.compress(packet_raw, 9)).decode(),
        DRIVER_SHA=identity(members["transport/TRANSPORT_DRIVER.py"])["sha256"],
        HELPER_SHA=identity(members["transport/transport_io.py"])["sha256"], PACKET_SHA=identity(packet_raw)["sha256"])
    for key, value in substitutions.items():
        template = template.replace("__"+key+"__", value)
    source = template.encode()
    ast.parse(source, filename="source.py")
    if len(source) > 262144 or len(packet_raw) > 2*1024*1024:
        raise ValueError("entry or packet byte cap")
    # Recheck every original before the new immutable bundle is made visible.
    for path, expected in originals.items():
        exact(path, expected)
    TARGET.mkdir(mode=0o700)
    write(TARGET/"PACKET.json", packet_raw)
    write(TARGET/"source.py", source)
    for name, raw in input_raw.items():
        write(TARGET/"private_inputs"/name, raw)
    formal = dict(schema="hepta-private-input-manifest-v1", owning_task="ndu-shared-capture-ca8ebade3ce1-v1",
        is_private=True, license_name="Authorized-private-research-checkpoints-and-derived-views",
        license_description="Existing authorized past DAVIS bear-derived views and original private image/video weights; no new media or public redistribution.",
        total_bytes=sum(map(len, input_raw.values())),
        files=[dict(name=name, path=str(TARGET/"private_inputs"/name), **row) for name, row in sorted(input_ids.items())])
    formal_raw = encode(formal)
    write(TARGET/"PRIVATE_INPUT_MANIFEST_V1.json", formal_raw)
    run = dict(schema="hepta.shared-capture-transport-run-freeze.v1",
        preparation_scope="SOURCE_PACKAGING_ONLY", scientific_executions_at_freeze=0,
        source=identity(source), packet=identity(packet_raw), transport_freeze=identity(frozen),
        scientific_freeze=identity(members["metadata/SOURCE_FREEZE_V1.json"]), scientific_source_count=41,
        packet_members={name: identity(raw) for name, raw in sorted(members.items())},
        input_files=input_ids, private_input_directory=str(TARGET/"private_inputs"),
        original_prepared_input_directory=str(INPUT_ROOT), formal_private_manifest=identity(formal_raw),
        entry=str(TARGET/"source.py"),
        rog_argv=["/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python", "-B", str(TARGET/"source.py")],
        proposed_execution_directory=str(C/"execution/shared_capture_joint_actual_rog_v1"),
        workdir_contract="new isolated execution directory, distinct from source and bundle directories",
        resources=dict(affinity_cpus=1, requested_H_memory_max_bytes=2147483648,
            aggregate_enforcement_is_observed_not_required_or_inferred=True, per_process_rlimit_as_bytes=17179869184,
            scientific_internal_seconds=180, scientific_tree_seconds=240, external_H_seconds=600,
            torch_version="2.9.1+cpu", cuda_version=None, threads=1, interop_threads=1),
        expected_report_counts=COUNTS, expected_child_crash_exit_code=76, expected_fresh_resume_exit_code=0,
        normal_crash76_has_no_SOURCE_AFTER_or_ENTRY_RECEIPT=True,
        stdlib_prepare_does_not_validate_actual_Torch_typed_digest=True,
        expected_success_public_files=27, expected_success_private_tensor_files=4,
        expected_success_owner_databases=2, expected_fresh_nonraw_input_files=9,
        local_bounded_delivery=dict(single_bytes=4194304, total_including_manifest_bytes=100663296,
            files_including_manifest=30, reserved_provider_files=2,
            cloud_actual_contract_and_regular_file_declarations_require_operator_review=True),
        fixed_science_thresholds_unchanged=True, no_model_import_native_or_training_during_build=True,
        no_allocate_execute_or_retry_authorized_by_this_metadata=True)
    run_raw = encode(run)
    write(TARGET/"RUN_FREEZE_V1.json", run_raw)
    after = {path: identity(exact(path, row)) for path, row in originals.items()}
    for name, row in input_ids.items():
        exact(TARGET/"private_inputs"/name, row)
    receipt = dict(schema="hepta.shared-capture-source-build-receipt.v1", source_only=True,
        ast_scientific_files=parsed, private_input_files=len(input_ids), public_member_count=len(members),
        public_uncompressed_bytes=sum(map(len, members.values())), public_source_bytes=len(source),
        private_input_bytes=sum(map(len, input_raw.values())), all_read_bytes_exact=True,
        source_originals_unchanged=after == originals, source_originals_before=originals, source_originals_after=after,
        run_freeze=identity(run_raw), source=identity(source), packet=identity(packet_raw),
        formal_private_manifest=identity(formal_raw), scientific_invocations=0, model_imports=0,
        private_tensor_deserializations=0, native_invocations=0)
    write(TARGET/"BUILD_RECEIPT.json", encode(receipt))
    print(json.dumps({key: receipt[key] for key in ("source_only", "ast_scientific_files", "private_input_files",
        "public_member_count", "public_uncompressed_bytes", "public_source_bytes", "private_input_bytes",
        "source_originals_unchanged", "run_freeze", "source", "packet", "formal_private_manifest")}, sort_keys=True))


if __name__ == "__main__":
    main()
