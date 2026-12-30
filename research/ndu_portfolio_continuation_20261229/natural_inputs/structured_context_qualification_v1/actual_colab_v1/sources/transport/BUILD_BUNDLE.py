"""Bounded stdlib-only materialization of a reviewable CPU600 source bundle."""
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
    if config["schema"] != "hepta.structured-context-build-config.v1":
        raise ValueError("fixed build configuration")
    frozen = config["scientific_freeze"]
    declared = json.loads(checked(frozen["path"], pin(frozen)))
    loc = config["source_locations"]
    locations = json.loads(checked(loc["path"], pin(loc)))
    source_map = {r["relative_path"]:pin(r) for r in declared["files"]}
    if (declared["schema"] != "hepta.structured-context-source-freeze.v1"
            or len(source_map) != 23 or len(declared["files"]) != 23
            or len(locations["files"]) != 23
            or source_map != {r["relative_path"]:pin(r) for r in locations["files"]}):
        raise ValueError("unchanged twenty-three scientific sources")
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
    for row in locations["files"]:
        add("science_repo/"+row["relative_path"], row["source_path"], pin(row))
    for row in tf["files"]:
        add("transport/"+row["relative_path"], transport/row["relative_path"], pin(row))
    add("transport/TRANSPORT_SOURCE_FREEZE_V1.json", args.transport_freeze, tf_pin)
    add("transport/SCIENTIFIC_SOURCE_FREEZE_V1.json", frozen["path"], pin(frozen))
    add("transport/SCIENTIFIC_SOURCE_LOCATIONS_V1.json", loc["path"], pin(loc))
    for row in config["prerequisites"]:
        add("prerequisites/"+row["destination"], row["path"], pin(row))
    private = config["private_inputs"]
    if len(private) != 8 or sum(r["bytes"] for r in private.values()) != 1473682:
        raise ValueError("exact original eight inputs")
    for name, expected in private.items():
        if Path(name).name != name:
            raise ValueError("flat private basename")
        checked(Path(config["private_input_root"])/name, expected, 4194304)
    original_manifest = json.loads(checked(Path(config["private_input_root"])/"INPUT_MANIFEST.json", private["INPUT_MANIFEST.json"]))
    if original_manifest["files"] != {k:v for k,v in private.items() if k != "INPUT_MANIFEST.json"}:
        raise ValueError("original seven payload identities")
    environment = json.loads((output/"public_sources/transport/ENVIRONMENT_BINDING_V1.json").read_bytes())
    if environment["source_freeze_sha256"] != frozen["sha256"]:
        raise ValueError("explicit prerequisite environment is bound to this science")
    artifacts = (["structured_context_work/artifacts/training_public.volume%02d.zip" % i for i in range(4)]
        + ["structured_context_work/artifacts/training_private.volume%02d.zip" % i for i in range(24)]
        + ["structured_context_work/artifacts/structured_artifact_manifest.json"])
    run = dict(schema="hepta.structured-context-run-freeze.v1", status="PREPARED_NOT_EXECUTED",
        execution_route="colab_private_cpu600", request_id=config["request_id"],
        scientific_freeze=frozen, scientific_source_count=23,
        sources={k:v["identity"] for k,v in sources.items()},
        private_inputs=private, private_input_total_bytes=1473682,
        input_manifest_sha256=private["INPUT_MANIFEST.json"]["sha256"],
        environment_binding=sources["transport/ENVIRONMENT_BINDING_V1.json"]["identity"],
        expected_environment=environment["environment"], prerequisites=config["prerequisites"],
        resource_contract=dict(cpu_affinity_count=1, torch_threads=1, torch_interop_threads=1,
            per_process_AS_bytes=17179869184, file_size_limit_bytes=4194304,
            aggregate_memory_cap_established=False, H_memory_request=None,
            internal_seconds=180, whole_scientific_tree_seconds=240, provider_timeout_seconds=600),
        artifacts=artifacts, artifact_count=29, provider_reserved_outputs=2,
        user_maximum_bytes=92274688, reserved_provider_maximum_bytes=8388608,
        inclusive_output_maximum_bytes=100663296,
        original_full_zip_materialized=False, unchanged_stream_codec_sha256=sources["transport/volume_stream.py"]["identity"]["sha256"],
        result_scope="two independent fixed train samples; functional identity and gradient wiring; zero training",
        expected_work=dict(model_forward_entries=2, streams=24, dense_macs=53479936,
            block_events=2208, output_bytes=4948480, autograd_calls=4, fd_endpoints=16,
            private_tensors=16, scalar_roots=0, native_calls=0, training_updates=0),
        no_automatic_scientific_retry=True, archive_even_if_weak_or_failed_after_ECHILD=True,
        original_private_inputs_not_embedded=True, provider_allocation_performed_by_builder=False)
    run_raw = (json.dumps(run, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    write(output/"RUN_FREEZE_V1.json", run_raw)
    sources["transport/RUN_FREEZE_V1.json"] = dict(identity=identity(run_raw),
        compressed_b85=base64.b85encode(zlib.compress(run_raw, 9)).decode())
    write(output/"public_sources/transport/RUN_FREEZE_V1.json", run_raw)
    packet = dict(schema="hepta.structured-context-transport-packet.v1", source_count=len(sources),
        sources=sources, scientific_source_count=23, scientific_freeze_path="transport/SCIENTIFIC_SOURCE_FREEZE_V1.json",
        scientific_freeze_identity=pin(frozen), execution_route="colab_private_cpu600",
        private_inputs=private, input_manifest_sha256=private["INPUT_MANIFEST.json"]["sha256"],
        supervisor_identity=sources["transport/completion_supervisor.py"]["identity"],
        environment_binding_identity=sources["transport/ENVIRONMENT_BINDING_V1.json"]["identity"],
        expected_environment=environment["environment"])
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
    formal = dict(schema="hepta-private-input-manifest-v1", owning_task=config["request_id"],
        license_name="MIT-Fashion-MNIST_CC-BY-SA-4.0-FSDD_private-trained-checkpoints",
        is_private=True, total_bytes=1473682,
        files=[dict(name=name, path=str(Path(config["private_input_root"])/name), **expected)
            for name,expected in sorted(private.items())])
    document(output/"PRIVATE_INPUT_MANIFEST_V1.json", formal)
    after = {name:file_identity(name, max(262144, value["bytes"])) for name,value in before.items()}
    if after != before:
        raise ValueError("original source or input changed during pure packaging")
    result = dict(schema="hepta.structured-context-source-only-build.v1", passed=True,
        source=identity(entry_raw), packet=identity(raw), run_freeze=identity(run_raw),
        formal_input_manifest=file_identity(output/"PRIVATE_INPUT_MANIFEST_V1.json"),
        transport_freeze=tf_pin, build_config=config_pin, source_count=len(sources),
        scientific_source_count=23, private_input_files=8, private_input_bytes=1473682,
        ast_count=ast_count+1, original_before=before, original_after=after,
        source_bytes_within_256KiB=True, packet_bytes_within_4MiB=True,
        artifact_user_files=29, artifact_total_including_reserved=31,
        private_raw_embedded=False, model_calls=0, native_calls=0, scalar_calls=0,
        provider_calls=0, elapsed_seconds=time.monotonic()-began)
    document(output/"BUILD_RECEIPT.json", result)
    print(json.dumps({key:result[key] for key in ("passed", "source", "packet", "run_freeze",
        "formal_input_manifest", "source_count", "scientific_source_count", "private_input_bytes")}, sort_keys=True))


if __name__ == "__main__":
    main()
