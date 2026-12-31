"""Read only declared public JSON data through the normal CPU600 transport."""
import hashlib
import json
import os
from pathlib import Path
import re

ALLOWED = {"metadata/config.json": "config.json",
           "metadata/tokenizer.json": "tokenizer.json",
           "metadata/tokenizer_config.json": "tokenizer_config.json"}
ATTESTATION_SCHEMA = "hepta-colab-private-input-attestation-cpu600-v1"
DATA_CAP = 3 * 1024 * 1024
TOTAL_CAP = 8 * 1024 * 1024


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "external_duplicate_json_key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: require(False, "external_nonfinite_json"))


def exact_path(value):
    require(isinstance(value, str) and value != "", "external_path_unavailable")
    path = Path(value)
    require(path.is_absolute() and ".." not in path.parts and path.resolve() == path,
            "external_path_identity")
    for item in (path, *path.parents):
        require(not item.is_symlink(), "external_symlink_forbidden")
    return path


def declarations(manifest, protocol):
    external = manifest.get("external_inputs")
    require(isinstance(external, dict) and set(external) == set(ALLOWED), "external_exact_json_roster")
    wanted = []
    for destination, name in sorted(ALLOWED.items(), key=lambda item: item[1]):
        item = external[destination]
        require(isinstance(item, dict) and set(item) == {"name", "bytes", "sha256"},
                "external_descriptor_fields")
        require(item["name"] == name and type(item["bytes"]) is int and 0 < item["bytes"] <= DATA_CAP,
                "external_descriptor_name_or_size")
        require(isinstance(item["sha256"], str) and re.fullmatch(r"[a-f0-9]{64}", item["sha256"]),
                "external_descriptor_hash")
        require(manifest["files"][destination] == {key: item[key] for key in ("bytes", "sha256")},
                "external_freeze_identity")
        wanted.append(dict(item))
    contract = protocol.get("external_input_contract", {})
    require(contract.get("schema") == "hepta-colab-private-inputs-cpu600-v1"
            and contract.get("resource_profile") == "private-ml-cpu600-as16g-art96m-v1"
            and contract.get("data_classification") == "public_metadata"
            and contract.get("transport_classification") == "private_authenticated_transport",
            "external_normal_protocol_identity")
    require(contract.get("files") == wanted and contract.get("total_bytes") == sum(i["bytes"] for i in wanted)
            and contract["total_bytes"] <= TOTAL_CAP, "external_inventory_or_total")
    require(isinstance(contract.get("manifest_sha256"), str)
            and re.fullmatch(r"[a-f0-9]{64}", contract["manifest_sha256"]), "external_manifest_hash")
    return external, wanted, contract


def load_external_inputs(manifest, protocol, receipt, read_bound, stage):
    external, wanted, contract = declarations(manifest, protocol)
    root = exact_path(os.environ.get("HEPTA_PRIVATE_INPUT_ROOT"))
    attestation_path = exact_path(os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION"))
    require(root.is_dir() and attestation_path.name == "hepta-input-attestation.json", "external_transport_paths")
    require({p.name for p in root.iterdir()} == {i["name"] for i in wanted}, "external_input_namespace")
    attestation_raw = read_bound(attestation_path, 65536, receipt, stage)
    attestation = parse(attestation_raw)
    require(isinstance(attestation, dict) and attestation.get("schema") == ATTESTATION_SCHEMA,
            "external_attestation_schema")
    binding = attestation.get("router_binding", {})
    require(isinstance(binding, dict) and set(binding) == {"task_id", "intent_sha256", "account_identity_sha256"}
            and binding.get("task_id") == protocol["request_id"], "external_task_binding")
    require(all(isinstance(binding[k], str) and re.fullmatch(r"[a-f0-9]{64}", binding[k])
                for k in ("intent_sha256", "account_identity_sha256")), "external_router_digest_format")
    require(attestation.get("manifest_sha256") == contract["manifest_sha256"]
            and attestation.get("files") == wanted and attestation.get("total_bytes") == contract["total_bytes"]
            and attestation.get("input_root") == str(root), "external_attestation_inventory")
    require(attestation.get("all_file_bytes_verified_before_child") is True
            and attestation.get("all_file_bytes_unchanged_after_child") is None,
            "external_attestation_before_outer_exit")
    loaded = {}
    for destination, name in sorted(ALLOWED.items()):
        path = exact_path(str(root / name))
        raw = read_bound(path, DATA_CAP, receipt, stage)
        require(identity(raw) == manifest["files"][destination], "external_full_file_identity")
        loaded[destination] = raw
    receipt[stage] = {"data_classification": "public_metadata",
        "transport_classification": "private_authenticated_transport",
        "files": wanted, "total_bytes": contract["total_bytes"],
        "manifest_sha256": contract["manifest_sha256"],
        "attestation": identity(attestation_raw), "task_id": binding["task_id"],
        "scope": "format and byte binding to the normal runtime attestation; external provider receipts remain required"}
    return loaded
