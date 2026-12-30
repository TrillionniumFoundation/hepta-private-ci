"""Create delivery-only projections of pinned historical public receipts.

This script performs no native/model/RPC call and never writes an input file.
The 20 source files are selected before execution. No private model is opened.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat


HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent.parent
INPUT_SHA256 = "a6eedb9a178ea01b93a93b959c09a38182dde3a5bc898d551ab551fae3777417"
ARTIFACT_STRINGS = ("artifact_id", "sha256", "source_sha256")
ARTIFACT_INTEGERS = ("byte_length", "changed_bytes")
ARTIFACT_BOOLEANS = (
    "behavior_evaluated", "exact_no_op", "production_eligible", "reused",
    "source_modified",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def relative_path(value: str) -> PurePosixPath:
    p = PurePosixPath(value)
    require(bool(p.parts) and not p.is_absolute(), "non-relative path")
    require(".." not in p.parts and "\\" not in value and "\x00" not in value,
            "unsafe relative path")
    require(not re.match(r"^[A-Za-z]:", value), "drive-prefixed path")
    return p


def read_source(entry: dict) -> tuple[Path, bytes]:
    relative = relative_path(entry["source_relative_path"])
    require(relative.parts[:2] == ("hepta-private-ci", "research"),
            "source outside declared research repository")
    path = WORKSPACE / relative
    require(path.resolve() == path, "symlink source or ancestor")
    require(stat.S_ISREG(path.lstat().st_mode), "source is not regular")
    require(path.stat().st_size <= 1_048_576, "source exceeds 1 MiB review cap")
    data = path.read_bytes()
    require(len(data) == entry["source_bytes"], "source size mismatch")
    require(sha256(data) == entry["source_sha256"], "source SHA mismatch")
    return path, data


def find_nonce_paths(value: object, prefix: str = "$") -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            position = prefix + "." + key
            if key == "launch_nonce":
                found.append(position)
            found.extend(find_nonce_paths(item, position))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(find_nonce_paths(item, f"{prefix}[{index}]"))
    return found


def json_differences(left: object, right: object, prefix: str = "$") -> list[str]:
    if type(left) is not type(right):
        return [prefix]
    if isinstance(left, dict):
        require(left.keys() == right.keys(), "nonce projection changed object keys")
        return [p for key in left for p in json_differences(left[key], right[key], prefix + "." + key)]
    if isinstance(left, list):
        require(len(left) == len(right), "nonce projection changed array length")
        return [p for i in range(len(left)) for p in json_differences(left[i], right[i], f"{prefix}[{i}]")]
    return [] if left == right else [prefix]


def nonce_projection(source: dict, entry: dict, placeholder: str) -> dict:
    declared = entry["redacted_json_paths"]
    require(sorted(find_nonce_paths(source)) == sorted(declared), "nonce location mismatch")
    result = copy.deepcopy(source)
    for position in declared:
        require(position.startswith("$.") and "[" not in position, "unexpected nonce path grammar")
        keys = position[2:].split(".")
        cursor = result
        for key in keys[:-1]:
            cursor = cursor[key]
            require(isinstance(cursor, dict), "nonce ancestor is not an object")
        require(keys[-1] == "launch_nonce", "non-nonce redaction refused")
        original_value = cursor[keys[-1]]
        require(isinstance(original_value, str) and len(original_value) == 32,
                "unexpected pinned nonce representation")
        cursor[keys[-1]] = placeholder
    require(sorted(json_differences(source, result)) == sorted(declared),
            "non-nonce semantic change")
    require(json.loads(encode(result)) == result, "JSON numeric roundtrip changed values")
    return result


def rpc_projection(source: dict, entry: dict) -> dict:
    require(source.get("jsonrpc") == "2.0", "not the pinned legacy RPC envelope")
    require(type(source.get("id")) is int and source["id"] >= 0, "invalid reply ID")
    result = source.get("result")
    require(isinstance(result, dict), "RPC result is not an object")
    operation = entry["operation"]
    facts: dict = {"rpc_reply_id": source["id"], "rpc_error_member_present": "error" in source}
    if operation == "initialize":
        flag = result["capabilities"]["resources"]["subscribe"]
        require(type(flag) is bool, "subscribe flag type")
        facts["resources_subscribe"] = flag
    else:
        require(type(result.get("isError")) is bool, "tool error flag type")
        blocks = result.get("content")
        require(isinstance(blocks, list) and len(blocks) == 1, "unexpected content block count")
        facts.update(tool_is_error=result["isError"], content_block_count=len(blocks))
        if operation == "expected_old_bytes_negative_control":
            require(result["isError"] is True, "negative control not an error")
            # The original error text is deliberately not copied or paraphrased.
        else:
            require(operation in {"patch", "restore"} and result["isError"] is False,
                    "unexpected artifact result")
            require(blocks[0].get("type") == "text", "unexpected artifact content type")
            artifact = json.loads(blocks[0]["text"])
            require(isinstance(artifact, dict), "artifact result type")
            for key in ARTIFACT_STRINGS:
                value = artifact[key]
                pattern = r"wa1_[0-9a-f]{64}" if key == "artifact_id" else r"[0-9a-f]{64}"
                require(isinstance(value, str) and re.fullmatch(pattern, value) is not None,
                        "unexpected whitelisted ID or SHA format")
                facts[key] = value
            for key in ARTIFACT_INTEGERS:
                value = artifact[key]
                require(type(value) is int and value >= 0, "invalid artifact count")
                facts[key] = value
            for key in ARTIFACT_BOOLEANS:
                value = artifact[key]
                require(type(value) is bool, "invalid artifact boolean")
                facts[key] = value
    return {
        "schema": "hepta.delivery.legacy-native-rpc-whitelist-projection.v1",
        "operation_from_declared_source_role": operation,
        "is_original_rpc_envelope": False,
        "new_native_or_model_execution": False,
        "original_source_commitment": {
            "sha256": entry["source_sha256"], "bytes": entry["source_bytes"],
        },
        "allowlisted_original_facts": facts,
        "original_paths_nonce_free_text_and_payload_excluded": True,
        "error_text_not_retained_or_reinterpreted": True,
    }


def create(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main() -> None:
    input_bytes = (HERE / "INPUTS.declared.json").read_bytes()
    require(sha256(input_bytes) == INPUT_SHA256, "declaration identity mismatch")
    declaration = json.loads(input_bytes)
    entries = declaration["files"]
    require(len(entries) == 20, "source inventory count")
    placeholder = declaration["nonce_placeholder"]
    require(placeholder == "[REDACTED: launch_nonce excluded from delivery]", "placeholder changed")
    require(declaration["raw_rpc_artifact_string_whitelist"] == list(ARTIFACT_STRINGS), "string whitelist changed")
    require(declaration["raw_rpc_artifact_integer_whitelist"] == list(ARTIFACT_INTEGERS), "integer whitelist changed")
    require(declaration["raw_rpc_artifact_boolean_whitelist"] == list(ARTIFACT_BOOLEANS), "boolean whitelist changed")
    prepared = []
    seen = set()
    nonce_files = nonce_fields = rpc_files = 0
    for entry in entries:
        source_path, source_bytes = read_source(entry)
        source = json.loads(source_bytes)
        require(isinstance(source, dict), "source JSON is not an object")
        original_archive = str(relative_path(entry["source_archive_path"]))
        archive = str(relative_path(entry["destination_archive_path"]))
        require(archive == "delivery_projections/" + original_archive, "projection archive alias changed")
        require(archive.casefold() not in seen, "archive path collision")
        seen.add(archive.casefold())
        if entry["kind"] == "nonce_only_json_projection":
            projection = nonce_projection(source, entry, placeholder)
            nonce_files += 1
            nonce_fields += len(entry["redacted_json_paths"])
        else:
            require(entry["kind"] == "legacy_native_rpc_whitelist_projection", "unknown projection kind")
            projection = rpc_projection(source, entry)
            rpc_files += 1
        projected_bytes = encode(projection)
        local_relative = "outputs/" + original_archive
        prepared.append((entry, source_path, projected_bytes, local_relative))
    require((nonce_files, nonce_fields, rpc_files) == (16, 17, 4), "projection counts changed")
    require(not (HERE / "outputs").exists(), "outputs already exist; no overwrite")
    mappings = []
    for entry, source_path, data, local_relative in prepared:
        create(HERE / local_relative, data)
        mappings.append({
            "kind": entry["kind"],
            "original_archive_path": entry["source_archive_path"],
            "original_bytes": entry["source_bytes"],
            "original_sha256": entry["source_sha256"],
            "source_relative_path": entry["source_relative_path"],
            "projected_relative_path": local_relative,
            "projected_archive_path": entry["destination_archive_path"],
            "projected_bytes": len(data), "projected_sha256": sha256(data),
            "redacted_json_paths": entry.get("redacted_json_paths", []),
            "original_archive_entry_must_be_excluded": True,
        })
    unchanged = []
    for entry, source_path, _, _ in prepared:
        _, data = read_source(entry)
        unchanged.append({"source_archive_path": entry["source_archive_path"],
                          "bytes": len(data), "sha256": sha256(data), "unchanged": True})
    mapping = {"schema": "hepta.delivery.projection-mapping.v1", "files": mappings}
    result = {
        "schema": "hepta.delivery.projection-result.v1", "status": "PASS_DELIVERY_PROJECTION_ONLY",
        "declaration_sha256": INPUT_SHA256,
        "builder_sha256": sha256(Path(__file__).read_bytes()),
        "source_file_count": 20, "projected_file_count": 20,
        "nonce_file_count": nonce_files, "nonce_field_count": nonce_fields,
        "legacy_rpc_file_count": rpc_files,
        "nonce_semantic_changes_only_at_declared_paths": True,
        "all_original_files_unchanged": True, "original_identities_after": unchanged,
        "original_rpc_envelopes_in_projected_files": 0,
        "new_native_calls": 0, "new_RPC_calls": 0, "new_model_calls": 0,
        "new_scientific_computations": 0, "scientific_and_Git_original_files_modified": 0,
        "read_scope": "The 20 declared original research receipts, declaration, builder, README and this directory's newly generated projection files; no plan-external private inputs.",
    }
    create(HERE / "MAPPINGS.json", encode(mapping))
    create(HERE / "RESULT.json", encode(result))
    manifest_files = []
    for path in sorted(HERE.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            manifest_files.append({"path": str(path.relative_to(HERE)), "bytes": len(data), "sha256": sha256(data)})
    create(HERE / "MANIFEST.json", encode({
        "schema": "hepta.delivery.projection-manifest.v1", "manifest_excludes_itself": True,
        "files": manifest_files, "file_count": len(manifest_files),
        "total_bytes": sum(item["bytes"] for item in manifest_files),
    }))
    print(json.dumps({"status": result["status"], "projected_files": 20,
                      "nonce_fields": 17, "legacy_RPC_envelopes_replaced": 4,
                      "originals_unchanged": True}))


if __name__ == "__main__":
    main()
