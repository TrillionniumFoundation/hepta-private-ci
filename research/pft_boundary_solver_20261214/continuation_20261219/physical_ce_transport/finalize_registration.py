"""Finalize exactly eight data fields after one admitted create/bind pair."""

import copy
import json
import math
from pathlib import Path

DYNAMIC_PATHS = (
    ("registered_cpu", "create", "bytes"),
    ("registered_cpu", "create", "sha256"),
    ("registered_cpu", "bind", "bytes"),
    ("registered_cpu", "bind", "sha256"),
    ("registered_cpu", "binding", "profile_hash"),
    ("registered_cpu", "binding", "endpoint"),
    ("registered_cpu", "binding", "kernel_id"),
    ("registered_cpu", "binding", "session_id"),
)


def render(value):
    return (json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False) + "\n").encode()


def leaf(value, path):
    for key in path:
        value = value[key]
    return value


def set_leaf(value, path, new):
    for key in path[:-1]:
        value = value[key]
    value[path[-1]] = new


def changed_fields(before, after, path=()):
    if isinstance(before, dict) and isinstance(after, dict):
        if set(before) != set(after):
            return [path + ("<key-set-changed>",)]
        result = []
        for key in before:
            result.extend(changed_fields(before[key], after[key], path + (key,)))
        return result
    return [] if type(before) is type(after) and before == after else [path]


def verify_create(core, template, outer, history):
    key = template["provision_key"]
    argv = [template["colab_cli"], template["account_alias"], "manage", "create",
            "--key", key, "--kind", "cpu", "--accelerator", "NONE",
            "--shape", "standard", "--resource-profile", "legacy-600s-32m-v1"]
    core.need(outer.get("argv") == argv and outer.get("returncode") == 0
              and outer.get("stderr") == "" and outer.get("timeout") is False
              and isinstance(outer.get("stdout"), str), "create_not_known_success")
    record = core.parse_json(outer["stdout"].encode())
    cpu = {"accelerator": "NONE", "shape": "STANDARD", "variant": "DEFAULT"}
    email = record.get("account_email")
    core.need(record.get("key") == key and record.get("phase") == "runtime_ready"
              and record.get("owned_runtime") is True and record.get("owned_kernel") is False
              and type(record.get("runtime_submit_attempts")) is int
              and record["runtime_submit_attempts"] == 1
              and type(record.get("kernel_submit_attempts")) is int
              and record["kernel_submit_attempts"] == 0
              and record.get("requested_spec") == record.get("actual_spec") == cpu
              and record.get("resource_contract") == template["registered_cpu"]["resource_contract"]
              and isinstance(email, str) and bool(email)
              and core.sha(email.casefold().encode()) == history["cpu_v2_account_sha256"]
              and all(isinstance(record.get(k), str) and bool(record[k]) for k in
                      ("endpoint", "client_session_id", "notebook_hash", "session_name", "created_at"))
              and record["endpoint"] != history["v6"]["original_binding"]["endpoint"]
              and record["client_session_id"] != history["v6"]["original_binding"]["session_id"],
              "create_owned_fresh_cpu_not_proven")
    return record


def make_protocol(core, template_raw, create_raw, bind_raw, history):
    template = core.parse_json(template_raw)
    core.need(template.get("provision_key") == "pft-ce-ray-53fa14228509-cloud-v3"
              and template.get("registered_run_id") == "pft-phys-twoowners-53fa-v7"
              and template["chain_registration"]["dynamic_fields"]
                  == [".".join(path) for path in DYNAMIC_PATHS]
              and all(leaf(template, path) is None for path in DYNAMIC_PATHS),
              "unregistered_finalizer_template")
    core.need(render(template) == template_raw, "noncanonical_registration_template")
    for raw in (create_raw, bind_raw):
        core.need(len(raw) <= 32768, "management_receipt_extent")
    create, bound = core.parse_json(create_raw), core.parse_json(bind_raw)
    for outer in (create, bound):
        wall = outer.get("wall_seconds")
        core.need(type(wall) in (float, int) and math.isfinite(wall) and wall >= 0,
                  "management_receipt_cost_invalid")
    created = verify_create(core, template, create, history)
    record = core.parse_json(bound.get("stdout", "").encode())
    email = created.get("account_email")
    core.need(isinstance(email, str) and bool(email)
              and record.get("account_email", "").casefold() == email.casefold()
              and core.sha(email.casefold().encode()) == history["cpu_v2_account_sha256"],
              "current_management_account_changed")
    result = copy.deepcopy(template)
    for name, raw in (("create", create_raw), ("bind", bind_raw)):
        result["registered_cpu"][name]["bytes"] = len(raw)
        result["registered_cpu"][name]["sha256"] = core.sha(raw)
    result["registered_cpu"]["binding"] = {
        "profile_hash": record.get("profile_hash"), "endpoint": record.get("endpoint"),
        "kernel_id": record.get("kernel_id"), "session_id": record.get("client_session_id")}
    admission = core.verify_current_cpu_binding(create_raw, bind_raw,
        result["registered_cpu"], result, history)
    core.need(set(changed_fields(template, result)) == set(DYNAMIC_PATHS),
              "finalizer_changed_unregistered_fields")
    raw = render(result)
    core.need(len(raw) <= 32768, "final_protocol_exceeds_registered_extent")
    return raw, result, admission


def verify_static_sources(core, source_root, static_raw, expected_static_sha):
    core.need(core.sha(static_raw) == core.pin(expected_static_sha), "static_manifest_changed")
    manifest = core.parse_json(static_raw)
    core.need(manifest.get("schema") == "pft.physical-ce.continuous-static-freeze.v1"
              and isinstance(manifest.get("files"), dict), "static_manifest_schema")
    for name, digest in manifest["files"].items():
        path = Path(name)
        core.need(not path.is_absolute() and ".." not in path.parts, "static_manifest_path")
        core.need(core.sha(core.regular_bytes(source_root / path, 262144)) == core.pin(digest),
                  "static_source_changed")
    return manifest


def finalize(core, source_root, static_raw, expected_static_sha, history):
    """Create-only final files; this function never invokes a command/provider."""
    manifest = verify_static_sources(core, source_root, static_raw, expected_static_sha)
    template_raw = core.regular_bytes(source_root / "PROTOCOL.template.json", 32768)
    core.need(core.sha(template_raw) == manifest["files"]["PROTOCOL.template.json"],
              "template_source_changed")
    template = core.parse_json(template_raw)
    record_path = core.safe_path(template["chain_registration"]["record_path"])
    targets = (source_root / "PROTOCOL.json", source_root / "TRANSPORT_SOURCE_FREEZE.json", record_path)
    for target in targets:
        core.safe_path(target)
        core.need(not target.exists() and not target.is_symlink(), "finalization_target_already_exists")
    create_raw = core.regular_bytes(Path(template["registered_cpu"]["create"]["path"]), 32768)
    bind_raw = core.regular_bytes(Path(template["registered_cpu"]["bind"]["path"]), 32768)
    protocol_raw, protocol, admission = make_protocol(core, template_raw, create_raw, bind_raw, history)
    files = {}
    for name in sorted(core.TRANSPORT_FILES):
        raw = protocol_raw if name == "PROTOCOL.json" else core.regular_bytes(source_root / name, 262144)
        if name != "PROTOCOL.json":
            core.need(core.sha(raw) == manifest["files"][name], "final_runtime_source_changed")
        files[name] = core.sha(raw)
    final_manifest = {"schema": "pft.physical-ce.transport-source-freeze.v1", "files": files}
    final_raw = core.canonical(final_manifest)
    registration = {
        "schema": "pft.physical-ce.final-registration.v1",
        "static_manifest_sha256": expected_static_sha,
        "template_sha256": core.sha(template_raw),
        "protocol_sha256": core.sha(protocol_raw),
        "transport_freeze_sha256": core.sha(final_raw),
        "scientific_freeze_sha256": protocol["scientific_freeze_sha256"],
        "provision_key": protocol["provision_key"],
        "run_id": protocol["registered_run_id"], "output": protocol["registered_output"],
        "changed_fields": [".".join(path) for path in DYNAMIC_PATHS],
        "create_receipt": protocol["registered_cpu"]["create"],
        "bind_receipt": protocol["registered_cpu"]["bind"],
        "current_cpu_admission": admission,
        "retired_v6_stop_sha256": history["v6"]["stop_sha256"],
        "retired_v6_cancel_sha256": history["v6"]["cancellation_sha256"],
        "code_bytes_changed": False, "known_alpha_supplied": False,
        "all_final_bytes_frozen_before_scientific_import": True}
    core.write_new(targets[0], protocol_raw)
    core.write_new(targets[1], final_raw)
    core.write_new(targets[2], core.canonical(registration))
    verify_static_sources(core, source_root, static_raw, expected_static_sha)
    core.need(core.regular_bytes(targets[0], 32768) == protocol_raw
              and core.regular_bytes(targets[1], 32768) == final_raw
              and core.regular_bytes(targets[2], 32768) == core.canonical(registration),
              "finalization_readback_mismatch")
    return registration


def verify_finalized(core, source_root, static_raw, expected_static_sha, history):
    manifest = verify_static_sources(core, source_root, static_raw, expected_static_sha)
    template_raw = core.regular_bytes(source_root / "PROTOCOL.template.json", 32768)
    template = core.parse_json(template_raw)
    create_raw = core.regular_bytes(Path(template["registered_cpu"]["create"]["path"]), 32768)
    bind_raw = core.regular_bytes(Path(template["registered_cpu"]["bind"]["path"]), 32768)
    expected, protocol, admission = make_protocol(core, template_raw, create_raw, bind_raw, history)
    registration = core.parse_json(core.regular_bytes(Path(template["chain_registration"]["record_path"]), 32768))
    core.need(core.regular_bytes(source_root / "PROTOCOL.json", 32768) == expected
              and registration.get("schema") == "pft.physical-ce.final-registration.v1"
              and registration.get("static_manifest_sha256") == expected_static_sha
              and registration.get("template_sha256") == manifest["files"]["PROTOCOL.template.json"]
              and registration.get("protocol_sha256") == core.sha(expected)
              and registration.get("current_cpu_admission") == admission
              and registration.get("changed_fields") == [".".join(p) for p in DYNAMIC_PATHS],
              "finalized_registration_changed")
    core.verify_manifest(source_root, registration["transport_freeze_sha256"],
        "TRANSPORT_SOURCE_FREEZE.json", core.TRANSPORT_FILES, "pft.physical-ce.transport-source-freeze.v1")
    return registration, protocol
