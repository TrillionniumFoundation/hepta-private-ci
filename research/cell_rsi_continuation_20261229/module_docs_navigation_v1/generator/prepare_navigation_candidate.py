"""Prepare reviewed source-navigation metadata; never apply it or run a gate.

The existing validator supplies path/identity semantics. No Rust tests, Git
writes, execution qualification, claim upgrades, or historical repinning occur.
"""

import argparse
import copy
import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys


VALIDATOR_SHA256 = "97fa00e45589a71f7901a6b27772108f25d5d070157e6b0b54d0ef74ee4fb7fa"
INVENTORY_SHA256 = "1005da6a60cd196b2ebf75044d92446c1b293ae5ad0850405aceff1fa31619fc"
OLD_AUTOMATION_SYMBOL = "AutomationStore::dispatch_authorized_effect"
CURRENT_AUTOMATION_SYMBOL = "AutomationStore::execute_authorized_taskflow_effect"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def nonidentity_metadata(row):
    value = copy.deepcopy(row)
    for key in ("mappingSourceIdentityMode", "sourceIdentityPolicy", "observedAtHead", "observedSourcePaths", "sourceObjects"):
        value.pop(key, None)
    for operation in value["operations"]:
        operation.pop("sourceBlob", None)
        if value["module"] == "kernel.operations" and operation["operation"] == "automation_operation_consumer":
            if operation["nativeSymbol"] == CURRENT_AUTOMATION_SYMBOL:
                operation["nativeSymbol"] = OLD_AUTOMATION_SYMBOL
    evidence = value.get("exactSourceEvidence")
    if isinstance(evidence, dict) and evidence.get("kind") == "path_blob_manifest_v1":
        for entry in evidence["entries"]:
            entry.pop("blobSha", None)
    return value


def parse_failures(text, module_ids):
    prefix = "FAIL_HEPTA_MODULE_DOCS: implementation maps: FAIL_HEPTA_IMPLEMENTATION_MAPS: "
    require(text.startswith(prefix), "Expected original default module-docs failure")
    body = text[len(prefix):].rstrip("\n")
    pattern = re.compile(r"(?:^|; )(" + "|".join(re.escape(x) for x in module_ids) + r"): ")
    matches = list(pattern.finditer(body))
    require(bool(matches) and matches[0].start() == 0, "Unrecognized diagnostic prefix")
    failures = {}
    for index, match in enumerate(matches):
        mid = match.group(1)
        require(mid not in failures, "Duplicate module diagnostic")
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        message = body[match.end():end]
        require(
            message.startswith("mapped source/evidence changed after source observation: ")
            or message.startswith("source/evidence absent at historical anchor: ")
            or message == "stale source objects",
            "Non-navigation failure requires separate review: " + mid + ": " + message,
        )
        failures[mid] = message
    return failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--failure-log", type=Path, required=True)
    parser.add_argument("--failure-sha256", required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo, output = args.repository.resolve(), args.output.resolve()
    require(not output.exists(), "Create-only candidate directory already exists")
    require(not output.is_relative_to(repo), "Candidate must remain outside the repository")
    validator = repo / "scripts/hepta-implementation-maps.py"
    require(sha(validator.read_bytes()) == VALIDATOR_SHA256, "Validator identity changed")
    inventory_raw = args.inventory.read_bytes()
    require(sha(inventory_raw) == INVENTORY_SHA256, "Diagnostic inventory identity changed")
    inventory = json.loads(inventory_raw)
    inventory_by_id = {row["module"]: row for row in inventory["modules"]}
    failure_raw = args.failure_log.read_bytes()
    require(sha(failure_raw) == args.failure_sha256, "Original diagnostic stream identity changed")

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(repo / "scripts"))
    spec = importlib.util.spec_from_file_location("reviewed_module_map_validator", validator)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    candidate = module.current_source_base()
    require(candidate["commit"] == args.expected_head, "Candidate HEAD changed")
    require(candidate == inventory["head"], "Inventory belongs to another candidate")
    module.require_clean_candidate(candidate)
    definitions = module.load("docs/modules/MODULES.json")["modules"]
    by_id = {row["id"]: row for row in definitions}
    require(set(by_id) == set(inventory_by_id), "Module membership changed")
    failures = parse_failures(failure_raw.decode(), by_id)

    pending, checked_paths = [], set()
    for mid in sorted(failures):
        relative = f"docs/modules/{mid}/IMPLEMENTATION_MAP.json"
        original_raw = (repo / relative).read_bytes()
        frozen = inventory_by_id[mid]
        require(sha(original_raw) == frozen["map_sha256"], "Map changed after review: " + mid)
        require(module.git("rev-parse", f"HEAD:{relative}") == git_blob(original_raw), "Uncommitted map: " + mid)
        old = module.load(relative)
        require(not module.validate_claim_types(old), "Positive execution claims require independent qualification: " + mid)
        module.checked_identity(old["sourceBase"], candidate)
        roots = module.resolve_source_roots(repo, by_id[mid])
        reasons = [failures[mid]]
        absence_prefix = "source/evidence absent at historical anchor: "
        if failures[mid].startswith(absence_prefix):
            absent = failures[mid][len(absence_prefix):]
            require(absent in frozen["mapped_evidence_paths"] + frozen["observedSourcePaths"], "Unknown absent path")
            # No lazy fetch: an unavailable tree is an environment failure. A
            # present tree entry with an unavailable blob is also not absence.
            entries = module.git("ls-tree", "-r", "--full-tree", old["sourceBase"]["commit"], "--", absent)
            require(not entries, "Historical path exists; materialize its object before rebinding: " + mid)

        new = copy.deepcopy(old)
        if mid == "kernel.operations":
            operation = next(op for op in new["operations"] if op["operation"] == "automation_operation_consumer")
            require(operation["nativeSymbol"] == OLD_AUTOMATION_SYMBOL, "Automation navigation changed")
            source = (repo / operation["sourcePath"]).read_text()
            require("pub async fn execute_authorized_taskflow_effect<" in source, "Current automation entrypoint absent")
            require("let operation_intent = intent.operation_intent_v1()?;" in source, "Operation-intent consumer not found")
            require("dispatch_authorized_effect" not in source, "Old automation name unexpectedly exists")
            operation["nativeSymbol"] = CURRENT_AUTOMATION_SYMBOL
            reasons.append("Correct the obsolete automation consumer name to the actual method at the unchanged source path; no state or authority claim changes.")

        new["mappingSourceIdentityMode"] = "exact_blob"
        new["sourceIdentityPolicy"] = "candidate_or_exact_observation_v1"
        new["observedAtHead"] = {
            **candidate,
            "interpretation": "Read-only current source navigation observation. Historical sourceBase is retained as provenance. No build, product execution, acceptance, activation, or release evidence is renewed.",
        }
        paths = set(module.tracked_source_paths(new))
        paths.update(new.get("observedSourcePaths", []))
        paths.update(roots)
        paths.update(new.get("declaredRoots", []))
        if any(root == "codex-rs" or root.startswith("codex-rs/") for root in roots):
            paths.update({"codex-rs/Cargo.toml", "codex-rs/Cargo.lock"})
        new["observedSourcePaths"] = sorted(paths)
        blob_bindings = []
        for operation in new["operations"]:
            source = operation.get("sourcePath")
            require(isinstance(source, str) and (repo / source).is_file(), "Exact mode requires a real operation source: " + mid)
            source_raw = (repo / source).read_bytes()
            blob = module.git("rev-parse", f"HEAD:{source}")
            require(blob == git_blob(source_raw), "Operation source differs from committed candidate: " + source)
            operation["sourceBlob"] = blob
            blob_bindings.append({"operation": operation["operation"], "path": source, "git_blob": blob, "sha256": sha(source_raw)})
        new["sourceObjects"] = module.current_source_objects(new)
        exact = new.get("exactSourceEvidence")
        if isinstance(exact, dict) and exact.get("kind") == "path_blob_manifest_v1":
            for entry in exact["entries"]:
                entry["blobSha"] = module.git("rev-parse", f"HEAD:{entry['path']}")
        require(new["sourceBase"] == old["sourceBase"], "Historical provenance must be unchanged")
        require(new.get("claimBoundary") == old.get("claimBoundary"), "Claim boundary changed")
        require(not module.validate_claim_types(new), "Execution claim introduced")
        require(new.get("completion") == old.get("completion"), "Completion claim changed")
        require(nonidentity_metadata(new) == nonidentity_metadata(old), "Metadata outside the reviewed navigation fields changed")
        module.validate_closed_world_bindings(new)
        module.validate_operation_inventory(mid, new["operations"])
        identity_paths = module.verify_source_identity(new, roots, candidate, check_checkout=False)
        checked_paths.update(identity_paths)
        require(new["sourceObjects"] == module.current_source_objects(new), "Current source objects changed")
        manifest_failures = []
        if isinstance(exact, dict) and exact.get("kind") == "path_blob_manifest_v1":
            module.validate_path_blob_manifest(new, mid, manifest_failures)
        require(not manifest_failures, "; ".join(manifest_failures))
        if mid == "learning.plasticity":
            require(module.plasticity_status_block(new) == module.plasticity_status_block(old), "Plasticity status prose would change")
            require(module.plasticity_current_state_projection(new) == module.plasticity_current_state_projection(old), "Plasticity state projection would change")
        new_raw = json_bytes(new)
        pending.append({"module": mid, "path": relative, "old_raw": original_raw, "new_raw": new_raw, "sourceBase": old["sourceBase"], "old_observation": old.get("observedAtHead"), "observedAtHead": new["observedAtHead"], "reasons": reasons, "operation_bindings": blob_bindings, "observed_paths": new["observedSourcePaths"], "row_identity_preflight": "passed existing source identity checks; not the full default gate"})

    module.require_clean_candidate(candidate, sorted(checked_paths))
    for item in pending:
        require((repo / item["path"]).read_bytes() == item["old_raw"], "Map changed during preparation")
    require(module.current_source_base() == candidate, "HEAD changed during preparation")
    output.mkdir(mode=0o700)
    patch = []
    manifest = []
    for item in pending:
        save(output / "original" / item["path"], item["old_raw"])
        save(output / "candidate" / item["path"], item["new_raw"])
        patch.extend(difflib.unified_diff(item["old_raw"].decode().splitlines(keepends=True), item["new_raw"].decode().splitlines(keepends=True), fromfile="a/" + item["path"], tofile="b/" + item["path"]))
        manifest.append({key: value for key, value in item.items() if key not in {"old_raw", "new_raw"}} | {"old_sha256": sha(item["old_raw"]), "new_sha256": sha(item["new_raw"]), "old_git_blob": git_blob(item["old_raw"]), "new_git_blob": git_blob(item["new_raw"])})
    patch_raw = "".join(patch).encode()
    save(output / "navigation.patch", patch_raw)
    save(output / "original-default-gate.stderr", failure_raw)
    result = {
        "schema": "hepta.reviewed-source-navigation-candidate.v1",
        "candidate": candidate,
        "validator_sha256": VALIDATOR_SHA256,
        "source_inventory_sha256": INVENTORY_SHA256,
        "original_default_failure_sha256": args.failure_sha256,
        "changed_maps": len(manifest),
        "modules": manifest,
        "patch_bytes": len(patch_raw),
        "patch_sha256": sha(patch_raw),
        "sourceBase_repointed": False,
        "execution_claims_changed": False,
        "source_or_ref_changes": False,
        "default_gate_rerun": False,
        "Rust_tests_or_scientific_calls": 0,
        "disposition": "Review candidate only. Root must inspect, apply, commit, then execute the unchanged default validator.",
    }
    save(output / "PATCH_MANIFEST.json", json_bytes(result))
    print(json.dumps({key: result[key] for key in ("changed_maps", "patch_bytes", "patch_sha256", "sourceBase_repointed", "execution_claims_changed", "default_gate_rerun")}))


if __name__ == "__main__":
    main()
