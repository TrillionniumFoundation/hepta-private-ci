"""Build the exact B01 V2 qualification packet without importing scientific sources."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transport_io import identity, read_exact, safe_relative, write, document, file_identity


def pin(row):
    return {key:row[key] for key in ("bytes", "sha256")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--config-sha256", required=True)
    parser.add_argument("--transport-freeze", required=True)
    parser.add_argument("--transport-freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    began = time.monotonic()
    os.umask(0o077)
    before = {}
    def checked(path, expected, maximum=262144):
        raw = read_exact(path, expected, maximum)
        name = str(Path(path))
        if name in before and before[name] != expected:
            raise ValueError("conflicting frozen source identity")
        before[name] = expected
        return raw
    config_pin = file_identity(args.config, 65536)
    tf_pin = file_identity(args.transport_freeze, 65536)
    if config_pin["sha256"] != args.config_sha256 or tf_pin["sha256"] != args.transport_freeze_sha256:
        raise ValueError("external configuration/freeze identity")
    config = json.loads(checked(args.config, config_pin))
    tf = json.loads(checked(args.transport_freeze, tf_pin))
    transport = Path(args.transport_freeze).parent
    if config["schema"] != "hepta.direct-stem-compatibility-build-config.v1":
        raise ValueError("fixed build configuration")
    frozen = config["scientific_freeze"]
    declared = json.loads(checked(frozen["path"], pin(frozen)))
    loc = config["source_locations"]
    locations = json.loads(checked(loc["path"], pin(loc)))
    source_map = {r["canonical_path"]:pin(r) for r in declared["sources"]}
    if (frozen["sha256"] != "1729582e72597cc24b6065a1c756e55edd93ce963a7547c7f7a59c8d9b92c07b"
            or len(source_map) != 20 or len(declared["sources"]) != 20
            or len(locations["sources"]) != 20
            or source_map != {r["canonical_path"]:pin(r) for r in locations["sources"]}):
        raise ValueError("unchanged twenty scientific sources")
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("new source-only bundle required")
    output.mkdir(mode=0o700, parents=True)
    sources, uncompressed, ast_count = {}, 0, 0
    def add(destination, source, expected):
        nonlocal uncompressed, ast_count
        safe_relative(destination)
        if destination in sources:
            raise ValueError("duplicate public packet member")
        raw = checked(source, expected)
        uncompressed += len(raw)
        if uncompressed > 2097152:
            raise ValueError("bounded decompressed packet")
        if destination.endswith(".py"):
            ast.parse(raw, filename=destination)
            ast_count += 1
        sources[destination] = dict(identity=expected,
            compressed_b85=base64.b85encode(zlib.compress(raw, 9)).decode())
        write(output/"public_sources"/destination, raw)
    for row in locations["sources"]:
        add("science_repo/"+row["canonical_path"], row["path"], pin(row))
    for row in tf["files"]:
        add("transport/"+row["relative_path"], transport/row["relative_path"], pin(row))
    add("transport/TRANSPORT_SOURCE_FREEZE_V1.json", args.transport_freeze, tf_pin)
    add("transport/SCIENTIFIC_SOURCE_FREEZE_V2.json", frozen["path"], pin(frozen))
    add("transport/SCIENTIFIC_SOURCE_LOCATIONS_V2.json", loc["path"], pin(loc))
    for row in config["prerequisites"]:
        add("prerequisites/"+row["destination"], row["path"], pin(row))
    if config.get("private_inputs") != {} or config.get("legacy_manifest_input") is not None:
        raise ValueError("current-profile smoke has no external inputs; legacy coverage is absent")
    private = {}
    eb = config["environment_binding"]
    add("transport/ENVIRONMENT_BINDING_V1.json", eb["path"], pin(eb))
    environment = json.loads(checked(eb["path"], pin(eb)))
    expected = environment["environment"]
    if (environment["source_freeze_sha256"] != frozen["sha256"]
            or environment["execution_route"] != config["execution_route"]
            or config["execution_route"] not in ("rog", "colab_cpu600")
            or expected["python_version"] != "3.12.3" or expected["torch_version"] != "2.9.1+cpu"
            or expected["cuda_version"] is not None or expected["dtype"] != "torch.float32"
            or expected["device"] != "cpu"):
        raise ValueError("explicit matching B01 F32 science/environment/route binding")
    if (type(expected.get("torch_git_version")) is not str
            or not 40 <= len(expected["torch_git_version"]) <= 64
            or any(c not in "0123456789abcdef" for c in expected["torch_git_version"])
            or type(expected.get("torch_config_sha256")) is not str
            or len(expected["torch_config_sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in expected["torch_config_sha256"])):
        raise ValueError("actual build metadata must be bound before packaging")
    artifacts = (["direct_stem_compatibility_work/artifacts/training_public.volume%02d.zip" % i for i in range(4)]
        + ["direct_stem_compatibility_work/artifacts/training_private.volume%02d.zip" % i for i in range(24)]
        + ["direct_stem_compatibility_work/artifacts/direct_stem_artifact_manifest.json"])
    if not 28 <= len(sources)+1 <= 64:
        raise ValueError("bounded final packet inventory")
    run = dict(schema="hepta.direct-stem-compatibility-run-freeze.v1", status="PREPARED_NOT_EXECUTED",
        execution_route=config["execution_route"], request_id=config["request_id"],
        scientific_freeze=frozen, scientific_source_count=20,
        sources={k:v["identity"] for k,v in sources.items()}, private_inputs={},
        private_input_total_bytes=0, legacy_manifest_input=None, historical_coverage=False,
        environment_binding=sources["transport/ENVIRONMENT_BINDING_V1.json"]["identity"],
        expected_environment=expected, prerequisites=config["prerequisites"],
        resource_contract=dict(cpu_affinity_count=1, torch_threads=1, torch_interop_threads=1,
            per_process_AS_bytes=17179869184, file_size_limit_bytes=4194304,
            aggregate_memory_cap_established=False,
            H_memory_request=2147483648 if config["execution_route"] == "rog" else None,
            internal_seconds=120, whole_scientific_tree_seconds=180, external_timeout_seconds=300),
        artifacts=artifacts, artifact_count=29, provider_reserved_outputs=2,
        user_maximum_bytes=92274688, reserved_provider_maximum_bytes=8388608,
        inclusive_output_maximum_bytes=100663296,
        original_full_zip_materialized=False, unchanged_stream_codec_sha256=sources["transport/volume_stream.py"]["identity"]["sha256"],
        result_scope="Current V2 analytic smoke load/state/export; no historical execution or semantic quality claim.",
        expected_work=dict(root_entries=6, root_completed=6, linear_entries=96,
            dense_macs=1830400, cell_updates=6400, returned_tensor_bytes=30688,
            loaders=4, assigned_scalars=148848, parameters=37212, rejections=25,
            analytic_builds=1, parameter_exports=1, backward_calls=0, optimizer_steps=0,
            native_numeric_calls=0),
        no_automatic_scientific_retry=True, archive_even_if_failed_after_ECHILD=True,
        no_external_private_inputs=True, provider_allocation_performed_by_builder=False)
    run_raw = (json.dumps(run, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    write(output/"RUN_FREEZE_V1.json", run_raw)
    sources["transport/RUN_FREEZE_V1.json"] = dict(identity=identity(run_raw),
        compressed_b85=base64.b85encode(zlib.compress(run_raw, 9)).decode())
    write(output/"public_sources/transport/RUN_FREEZE_V1.json", run_raw)
    packet = dict(schema="hepta.direct-stem-compatibility-transport-packet.v1", source_count=len(sources),
        sources=sources, scientific_source_count=20,
        scientific_freeze_path="transport/SCIENTIFIC_SOURCE_FREEZE_V2.json",
        scientific_freeze_identity=pin(frozen), scientific_freeze_schema=declared["schema"],
        execution_route=config["execution_route"], private_inputs={}, legacy_manifest_input=None,
        supervisor_identity=sources["transport/completion_supervisor.py"]["identity"],
        environment_binding_identity=sources["transport/ENVIRONMENT_BINDING_V1.json"]["identity"],
        expected_environment=expected)
    raw = (json.dumps(packet, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    if len(raw) > 2097152:
        raise ValueError("serialized packet byte cap")
    write(output/"PACKET.json", raw)
    entry = (transport/"PUBLIC_ENTRY_TEMPLATE.py").read_text()
    for placeholder, value in {
        "__PACKET_B85__":base64.b85encode(zlib.compress(raw, 9)).decode(),
        "__PACKET_SHA__":identity(raw)["sha256"],
        "__DRIVER_SHA__":sources["transport/TRANSPORT_DRIVER.py"]["identity"]["sha256"],
        "__HELPER_SHA__":sources["transport/transport_io.py"]["identity"]["sha256"],
        "__STREAM_SHA__":sources["transport/volume_stream.py"]["identity"]["sha256"]}.items():
        if entry.count(placeholder) != 1:
            raise ValueError("single rendered entry marker")
        entry = entry.replace(placeholder, value)
    entry_raw = entry.encode()
    if len(entry_raw) > 262144:
        raise ValueError("formal single source cap; no split-job workaround")
    ast.parse(entry, filename="source.py")
    write(output/"source.py", entry_raw)
    declaration = dict(schema="hepta.direct-stem-compatibility-artifact-declaration.v1",
        execution_route=config["execution_route"], request_id=config["request_id"],
        artifacts=artifacts, user_regular_files=29, reserved_provider_files=2,
        no_external_input_files=True,
        private_input_manifest_written=False, external_private_inputs=0,
        note="This source contains no private payload; final provider capability/admission belongs to the operator.")
    document(output/"ARTIFACT_DECLARATION_V1.json", declaration)
    after = {name:file_identity(name, max(262144, value["bytes"])) for name,value in before.items()}
    if after != before:
        raise ValueError("original source or input changed during pure packaging")
    result = dict(schema="hepta.direct-stem-compatibility-source-only-build.v1", passed=True,
        source=identity(entry_raw), packet=identity(raw), run_freeze=identity(run_raw),
        artifact_declaration=file_identity(output/"ARTIFACT_DECLARATION_V1.json"),
        transport_freeze=tf_pin, build_config=config_pin, source_count=len(sources),
        scientific_source_count=20, private_input_files=0, private_input_bytes=0,
        ast_count=ast_count+1, original_before=before, original_after=after,
        source_bytes_within_256KiB=True, packet_bytes_within_4MiB=True,
        artifact_user_files=29, artifact_total_including_reserved=31,
        private_raw_embedded=False, model_calls=0, native_calls=0, scalar_calls=0,
        provider_calls=0, elapsed_seconds=time.monotonic()-began)
    document(output/"BUILD_RECEIPT.json", result)
    print(json.dumps({key:result[key] for key in ("passed", "source", "packet", "run_freeze",
        "artifact_declaration", "source_count", "scientific_source_count", "private_input_bytes")}, sort_keys=True))


if __name__ == "__main__":
    main()
