"""Static source/data split for the declared CPU600 interface; never submit jobs."""
import argparse
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

ROOT = Path(__file__).resolve().parent
PREVIOUS = ROOT.parent / "greedy_colab_preflight_v1/prepared_v2"
TASK = "pft971240-pythia-colab-metadata-preflight-20261231-v3"
WORK = "pft971240_pythia_colab_metadata_preflight_v3"
EXTERNAL = {"metadata/config.json": "config.json", "metadata/tokenizer.json": "tokenizer.json",
            "metadata/tokenizer_config.json": "tokenizer_config.json"}
SOURCE_CAP = 262144
V2_ARCHIVE = {"bytes": 648930, "sha256": "bab06c165710220d64f144146352c9e9b944ded2e4f8457529eadd63f3c07021"}
V2_FREEZE = {"bytes": 3992, "sha256": "a6181819379ef49902b170530da2cbd16adaadcf743d5fab7b153d385957c58e"}
V2_BUNDLE = {"bytes": 880906, "sha256": "2baeecc083a54735958d749cb7e1008028f50cbb3db0922ce081884b3eee47bc"}


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def body(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def save(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)


def archive(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as target:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            target.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def tool_json(value):
    if "value" in value:
        value = value["value"]
    for row in value["content"]:
        if row["type"] == "text":
            return json.loads(row["text"])
    raise ValueError("missing original tool JSON")


def main(args):
    parent = args.remote_parent
    if not parent.is_absolute() or ".." in parent.parts or not args.hepta_compute.is_absolute():
        raise ValueError("explicit absolute future staging targets required")
    previous_manifest = json.loads((PREVIOUS / "BUNDLE_MANIFEST_V2.json").read_bytes())
    payload = (PREVIOUS / "SOURCE_PAYLOAD_V2.zip").read_bytes()
    if ident(payload) != V2_ARCHIVE or previous_manifest["source_archive"] != V2_ARCHIVE or previous_manifest["bundle"] != V2_BUNDLE:
        raise ValueError("original V2 archive identity")
    with zipfile.ZipFile(io.BytesIO(payload)) as original:
        files = {name: original.read(name) for name in original.namelist()}
    previous_freeze_raw = files.pop("SOURCE_FREEZE.json")
    if ident(previous_freeze_raw) != V2_FREEZE:
        raise ValueError("original V2 freeze identity")
    previous_freeze = json.loads(previous_freeze_raw)
    if set(files) != set(previous_freeze["files"]):
        raise ValueError("original V2 member set")
    for name, wanted in previous_freeze["files"].items():
        if ident(files[name]) != wanted:
            raise ValueError("original V2 member identity")
    data = {name: files.pop(name) for name in EXTERNAL}
    for raw in data.values():
        if not isinstance(json.loads(raw), dict):
            raise ValueError("external original JSON data required")
    old_protocol = json.loads(files["PROTOCOL_V1.json"])
    for alias, name in (("bounded_bundle.py.in", "bounded_bundle_v3.py.in"),
                        ("build_preflight.py", "build_preflight_v3.py"),
                        ("external_data_v3.py", "external_data_v3.py"),
                        ("DATA_TRANSPORT_V3_ZH.md", "DATA_TRANSPORT_V3_ZH.md"),
                        ("EXTERNAL_DATA_TRANSPORT_V3.patch", "EXTERNAL_DATA_TRANSPORT_V3.patch")):
        files[alias] = (ROOT / name).read_bytes()
    contracts = ROOT / "contract_sources"
    normal_sources = {name: ident((contracts / name).read_bytes()) for name in
                      ("colab_private_cpu600.py", "resource_profiles.py", "runtime-files.json")}
    failure_raw = (contracts / "PREFLIGHT_COLAB_PLAN_FAILURE_V2.private.json").read_bytes()
    failure = json.loads(failure_raw)
    records = failure["records"]
    terminal = tool_json(records["greedy_colab_preflight_plan_status_v2"])
    output = tool_json(records["greedy_colab_preflight_plan_read_v2"])
    stdout = bytes.fromhex(output["stdout"]["bytes_hex"])
    if (terminal.get("state") != "failed" or terminal.get("exit_code") != 2
            or terminal.get("terminal_publication_confirmed") is not True
            or len(stdout) != 73 or json.loads(stdout)["error"]["code"] != "COLAB_SOURCE_LIMIT_EXCEEDED"
            or failure["new_execute_calls"] != 0):
        raise ValueError("preserved V2 normal-plan failure identity")
    previous_failure = {"schema": "hepta.greedy-colab-preflight.prior-plan-failure-projection.v1",
        "private_original": ident(failure_raw), "old_request_id_used": old_protocol["request_id"],
        "state": "failed", "exit_code": 2, "terminal_publication_confirmed": True,
        "stdout": ident(stdout), "stdout_json": json.loads(stdout), "execute_calls": 0,
        "source": previous_manifest["bundle"], "new_source_requires_new_request_identity": True}
    files["PRIOR_PLAN_FAILURE_V2.public.json"] = body(previous_failure)
    inventory = [{"name": EXTERNAL[name], **ident(raw)} for name, raw in
                 sorted(data.items(), key=lambda item: EXTERNAL[item[0]])]
    remote_data = parent / (TASK + "-inputs")
    remote_source = parent / (TASK + ".py")
    remote_manifest = parent / (TASK + ".inputs.json")
    declaration = {"schema": "hepta-private-input-manifest-v1", "owning_task": TASK,
        "is_private": True, "license_name": "Apache-2.0",
        "total_bytes": sum(row["bytes"] for row in inventory),
        "files": [dict(row, path=str(remote_data / row["name"])) for row in inventory]}
    declaration_raw = body(declaration)
    if len(inventory) > 16 or any(row["bytes"] > 4 << 20 for row in inventory) or declaration["total_bytes"] > 8 << 20:
        raise ValueError("normal CPU600 data caps")
    external = {name: {"name": EXTERNAL[name], **ident(raw)} for name, raw in sorted(data.items())}
    protocol = dict(old_protocol)
    protocol.update(request_id=TASK, source_revision=3, provider="colab",
        status="prepared_waiting_root_review_no_new_plan_or_execute",
        source_limit_bytes=SOURCE_CAP, prior_plan_failure=previous_failure,
        external_input_contract={"schema": "hepta-colab-private-inputs-cpu600-v1",
            "resource_profile": "private-ml-cpu600-as16g-art96m-v1", "normal_timeout_seconds": 600,
            "manifest_sha256": ident(declaration_raw)["sha256"], "files": inventory,
            "total_bytes": declaration["total_bytes"], "data_classification": "public_metadata",
            "transport_classification": "private_authenticated_transport", "manifest_is_private_flag": True,
            "license_name": "Apache-2.0", "license_evidence": "official current repository model card; pinned README read unavailable",
            "protocol_source": normal_sources["colab_private_cpu600.py"],
            "resource_source": normal_sources["resource_profiles.py"]},
        input_data_contains_executable_code=False, all_executable_files_remain_in_source=True,
        effective_inherited_file_cap_bytes=4 << 20,
        source_bindings={name: ident(files[name]) for name in
            ("preflight_runner.py", "bounded_bundle.py.in", "wire_process_cleanup_v2.py", "external_data_v3.py")})
    files["PROTOCOL_V1.json"] = body(protocol)
    syntax = []
    for name, raw in sorted(files.items()):
        if name.endswith(".py") or name.endswith(".py.in"):
            ast.parse(raw, filename=name)
            syntax.append({"path": name, **ident(raw), "ast_parse": "passed"})
    for name in ("bounded_bundle.py.in", "build_preflight.py", "external_data_v3.py"):
        if len(files[name].splitlines()) >= 500:
            raise ValueError("new handwritten source line cap")
    all_identities = {name: ident(raw) for name, raw in sorted({**files, **data}.items())}
    freeze = {"schema": "hepta.greedy-colab-preflight.source-freeze.v1", "files": all_identities,
        "external_inputs": external,
        "build_scope": "static AST/hash/archive only; external data is exactly three original public JSON files"}
    files["SOURCE_FREEZE.json"] = body(freeze)
    payload = archive(files)
    combined_bytes = sum(map(len, files.values())) + sum(map(len, data.values()))
    if len(files) > 40 or len(payload) > 3 << 20 or combined_bytes > 4 << 20:
        raise ValueError("unchanged archive or combined staging caps")
    substitutions = {"__ARCHIVE_B64__": base64.b64encode(payload).decode(),
        "__ARCHIVE_SHA256__": ident(payload)["sha256"],
        "__FREEZE_SHA256__": ident(files["SOURCE_FREEZE.json"])["sha256"],
        "__PROTOCOL_SHA256__": ident(files["PROTOCOL_V1.json"])["sha256"]}
    bundle = files["bounded_bundle.py.in"].decode()
    for token, value in substitutions.items():
        if bundle.count(token) != 1:
            raise ValueError("exact template placeholder count")
        bundle = bundle.replace(token, value)
    bundle = bundle.encode()
    ast.parse(bundle, filename="GREEDY_COLAB_PREFLIGHT_V3.py")
    if len(bundle) > SOURCE_CAP:
        raise ValueError("normal Colab source limit remains exceeded")
    source_manifest = json.loads(files["source/SOURCE_MANIFEST.json"])
    original_sources = {}
    for row in source_manifest["files"]:
        name = "source/" + row["path"]
        got = ident(files[name])
        if got != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("original six-source identity")
        original_sources[name] = got
    if len(original_sources) != 6 or len(data) != 3 or any(not name.endswith(".json") for name in data):
        raise ValueError("source and external data separation")
    checks = {"schema": "hepta.greedy-colab-preflight.static-build-checks.v3", "ast": syntax,
        "source_limit_bytes": SOURCE_CAP, "source_bytes": len(bundle),
        "source_headroom_bytes": SOURCE_CAP-len(bundle), "source_within_limit": True,
        "external_data": external, "external_total_bytes": declaration["total_bytes"],
        "external_contains_code": False, "all_executable_files_in_code_archive": True,
        "original_six_sources_unchanged": original_sources,
        "runner_unchanged": ident(files["preflight_runner.py"]) == previous_freeze["files"]["preflight_runner.py"],
        "cleanup_unchanged": ident(files["wire_process_cleanup_v2.py"]) == previous_freeze["files"]["wire_process_cleanup_v2.py"],
        "combined_code_and_data_bytes": combined_bytes, "normal_source_files_read": normal_sources,
        "new_control_runs": 0, "old_control_runs": 0, "official_dependency_imports": 0,
        "tokenizer_instantiations": 0, "model_instantiations": 0, "model_forwards": 0,
        "weight_downloads": 0, "cloud_plan_or_execute": 0,
        "scope": "static packaging only; new transport helper has not been run or qualified"}
    target = ROOT / "prepared_v3"
    target.mkdir(mode=0o700, exist_ok=False)
    (target / "inputs").mkdir(mode=0o700)
    for name in ("PROTOCOL_V1.json", "SOURCE_FREEZE.json", "PRIOR_PLAN_FAILURE_V2.public.json",
                 "PRIMARY_SOURCES.json", "SOURCE_CONFIRMATION.public.json"):
        save(target / name, files[name])
    save(target / "SOURCE_CODE_PAYLOAD_V3.zip", payload)
    save(target / "GREEDY_COLAB_PREFLIGHT_V3.py", bundle)
    save(target / "PRIVATE_INPUT_MANIFEST_V3.private.json", declaration_raw)
    for internal, raw in data.items():
        save(target / "inputs" / EXTERNAL[internal], raw)
    save(target / "STATIC_BUILD_CHECKS_V3.json", body(checks))
    artifacts = ("result/COLLECTED_PUBLIC.json", "result/PREFLIGHT_REPORT.json", "result/PREPARATION_STATUS.json",
        "result/PREFLIGHT_EVENTS.jsonl", "result/prepared/INPUTS.json", "result/prepared/SOFTWARE_LOCK.json",
        "result/prepared/PROTOCOL.json", "result/BUNDLE_EXECUTION.private.json", "CHILD_STDOUT.txt", "CHILD_STDERR.private.txt")
    plan_args = ["plan", "--provider", "colab", "--accelerator", "cpu", "--timeout", "600", "--json",
        "--request-id", TASK, "--source", str(remote_source), "--private-input-manifest", str(remote_manifest),
        "--colab-private-inputs-cpu600-v1", "--colab-resource-profile", "private-ml-cpu600-as16g-art96m-v1"]
    for name in artifacts:
        plan_args.extend(("--artifact", WORK + "/" + name))
    request = {"host": "rog", "executable": str(args.hepta_compute), "args": plan_args, "cwd": str(parent),
        "idempotency_key": "pft971240-pythia-colab-metadata-preflight-plan-v3", "cpu_quota_percent": 100,
        "memory_max_bytes": 1073741824, "nice": 15, "timeout_seconds": 180}
    save(target / "PLAN_REQUEST_V3.private.json", body(request))
    staging = {"schema": "hepta.greedy-colab-preflight.staging-manifest.v3", "state": "draft_no_upload_or_plan",
        "targets_are_fresh_design_paths_not_observed_existing": True,
        "files": [{"local": "GREEDY_COLAB_PREFLIGHT_V3.py", "remote": str(remote_source), **ident(bundle)},
            {"local": "PRIVATE_INPUT_MANIFEST_V3.private.json", "remote": str(remote_manifest), **ident(declaration_raw)}]
            + [{"local": "inputs/" + row["name"], "remote": str(remote_data / row["name"]),
                "bytes": row["bytes"], "sha256": row["sha256"]} for row in inventory],
        "file_mode": "0600", "directory_mode": "0700", "regular_single_link_no_symlink": True,
        "owner_must_match_normal_cli_process": True, "automatic_reserved_artifacts_not_requested_manually": True,
        "runtime_reserved_artifacts": ["hepta-input-attestation.json", "hepta-process-resources.json"],
        "new_request_id": TASK, "prior_request_id_already_used": old_protocol["request_id"]}
    save(target / "STAGING_MANIFEST_V3.private.json", body(staging))
    manifest = {"schema": "hepta.greedy-colab-preflight.bundle-manifest.v3", "status": "prepared_not_executed",
        "source_archive": ident(payload), "source_freeze": ident(files["SOURCE_FREEZE.json"]),
        "protocol": ident(files["PROTOCOL_V1.json"]), "bundle": ident(bundle),
        "input_manifest": ident(declaration_raw), "archive_members": len(files), "source_limit_bytes": SOURCE_CAP,
        "source_unpacked_bytes": sum(map(len, files.values())), "combined_code_and_data_bytes": combined_bytes,
        "external_data_classification": "public_metadata", "external_transport_classification": "private_authenticated_transport",
        "files": {str(p.relative_to(target)): ident(p.read_bytes()) for p in sorted(target.rglob("*")) if p.is_file()}}
    save(target / "BUNDLE_MANIFEST_V3.json", body(manifest))
    print(json.dumps(manifest, sort_keys=True, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote-parent", type=Path, required=True)
    parser.add_argument("--hepta-compute", type=Path, required=True)
    main(parser.parse_args())
