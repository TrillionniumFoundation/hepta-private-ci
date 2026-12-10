#!/usr/bin/env python3
"""Verify generated source identities and the explicit partial product boundary.

Runtime qualification is a separate gate. These checks verify the reviewed base,
current source blobs, native operation mappings, and public caller inventory.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "docs/modules/context.compiler/IMPLEMENTATION_MAP.json"
CURRENT_PATH = ROOT / "docs/modules/context.compiler/CURRENT_PRODUCT_PATH.md"
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")


class Invalid(ValueError):
    pass


def need(condition: bool, message: str) -> None:
    if not condition:
        raise Invalid(message)


def unique_pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        need(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def git(*args: str) -> str:
    process = subprocess.run(
        ["git", "--literal-pathspecs", *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    need(
        process.returncode == 0,
        process.stderr.strip() or f"git {' '.join(args)} failed",
    )
    return process.stdout.strip()


def source_contains(path: str, symbol: str) -> None:
    candidate = ROOT / path
    need(candidate.is_file(), f"missing source path: {path}")
    need(
        re.search(rf"\b{re.escape(symbol)}\b", candidate.read_text()) is not None,
        f"missing symbol {symbol} in {path}",
    )


def main() -> None:
    need(MAP.is_file(), "missing implementation map")
    need(CURRENT_PATH.is_file(), "missing current product path")
    row = json.loads(MAP.read_text(), object_pairs_hook=unique_pairs)
    need(row.get("schema") == "hepta.module-implementation-map.v3", "map schema")
    need(row.get("schemaVersion") == 3, "map schema version")
    need(row.get("module") == "context.compiler", "map module")
    need(
        row.get("productionImplementation") is False,
        "production closure must remain unclaimed",
    )
    status = row.get("status", {})
    need(status.get("productComposition") == "partial", "product composition boundary")
    need(status.get("v2ProviderClosure") == "incomplete", "provider closure boundary")
    need(
        status.get("currentHeadQualification") == "absent",
        "no source-only qualification claim",
    )

    base = row.get("sourceBase")
    need(isinstance(base, dict) and set(base) == {"commit", "tree"}, "source base")
    commit, tree = base["commit"], base["tree"]
    need(isinstance(commit, str) and HEX40.fullmatch(commit) is not None, "base commit")
    need(isinstance(tree, str) and HEX40.fullmatch(tree) is not None, "base tree")
    need(git("rev-parse", f"{commit}^{{tree}}") == tree, "base tree mismatch")
    git("merge-base", "--is-ancestor", commit, "HEAD")
    generated = row.get("generated", {})
    need(generated.get("reviewedBaseSha") == commit, "generated base commit binding")
    need(generated.get("reviewedBaseTree") == tree, "generated base tree binding")

    operations = row.get("nativeOperations")
    need(isinstance(operations, list) and operations, "native operations")
    by_name = {}
    for entry in operations:
        need(isinstance(entry, dict), "operation entry")
        name = entry.get("operation")
        need(isinstance(name, str) and name not in by_name, "operation identity")
        by_name[name] = entry
    required_operations = {
        "verify_admission_snapshot_v2",
        "verify_admission_snapshot_successor_v2",
        "verify_admission_v2",
        "compile_v2",
        "record_serialization",
        "build_attachment",
        "prepare_delivery_v2",
        "observe_delivery",
    }
    for name in required_operations:
        entry = by_name.get(name, {})
        need(entry.get("nativeSymbol") == name, f"operation symbol: {name}")
        need(
            entry.get("sourcePath") == "codex-rs/hepta-context-compiler/src/v2.rs",
            f"operation source: {name}",
        )
        need(
            isinstance(entry.get("state"), str) and entry["state"],
            f"operation boundary: {name}",
        )
        source_contains(entry["sourcePath"], name)

    callers = row.get("productComposition", {}).get("callers")
    need(isinstance(callers, list) and callers, "product callers")
    caller_keys = set()
    for entry in callers:
        need(isinstance(entry, dict), "caller entry")
        path, symbol = entry.get("sourcePath"), entry.get("nativeSymbol")
        need(isinstance(path, str) and isinstance(symbol, str), "caller binding")
        source_contains(path, symbol)
        caller_keys.add((path, symbol))
    required_callers = {
        ("codex-rs/hepta-agentd/src/prompt_runtime.rs", "AgentdPromptPipelineOwner"),
        ("codex-rs/hepta-agentd/src/prompt_runtime.rs", "compile_and_stage"),
        (
            "codex-rs/hepta-intelligence/src/qualified_prompt_context.rs",
            "compile_qualified_v3",
        ),
        ("codex-rs/ext/hepta-prompt/src/lib.rs", "new_context_compiler_v2"),
        (
            "codex-rs/core/src/model_provider_policy/attempt_owner.rs",
            "LeaseFinalRequestObserver",
        ),
    }
    need(required_callers.issubset(caller_keys), "required product callers missing")

    anchor = row.get("sourceAnchor", {})
    objects = anchor.get("objects")
    need(isinstance(objects, list) and objects, "source objects")
    digest = anchor.get("sha256")
    need(
        isinstance(digest, str) and HEX64.fullmatch(digest) is not None,
        "source fingerprint",
    )
    canonical = json.dumps(
        objects, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    need(
        hashlib.sha256(canonical.encode()).hexdigest() == digest,
        "source fingerprint mismatch",
    )
    seen = set()
    for entry in objects:
        need(
            isinstance(entry, dict) and set(entry) == {"path", "blob"},
            "source object entry",
        )
        path, blob = entry["path"], entry["blob"]
        need(isinstance(path, str) and path and path not in seen, "source path")
        need(isinstance(blob, str) and HEX40.fullmatch(blob) is not None, "source blob")
        need((ROOT / path).is_file(), f"missing source: {path}")
        git("ls-files", "--error-unmatch", "--", path)
        need(git("hash-object", "--", path) == blob, f"source drift: {path}")
        seen.add(path)
    required_sources = {
        "codex-rs/hepta-context-compiler/src/v2.rs",
        "codex-rs/hepta-context-compiler/src/provider_request.rs",
        "codex-rs/hepta-context-compiler/src/provider_bound.rs",
        "codex-rs/hepta-context-compiler/src/qualified_codec.rs",
        "codex-rs/hepta-intelligence/src/prompt_delivery.rs",
        "codex-rs/hepta-intelligence/src/qualified_prompt_context.rs",
        "codex-rs/hepta-agentd/src/provider_bound_prompt_store.rs",
        "codex-rs/ext/hepta-prompt/src/lib.rs",
        "codex-rs/ext/hepta-prompt/src/legacy.rs",
        "codex-rs/core/src/model_provider_policy/ephemeral_input.rs",
        "codex-rs/Cargo.lock",
        "MODULE.bazel.lock",
    }
    need(required_sources.issubset(seen), "source inventory is incomplete")
    namespaces = row.get("proofNamespaces", [])
    need(
        {entry.get("namespace") for entry in namespaces}
        == {"crate root", "provider_bound", "qualified_codec"},
        "distinct proof namespace inventory",
    )
    for entry in namespaces:
        need(entry.get("sourcePath") in seen, "namespace source binding")
        need(
            isinstance(entry.get("contract"), str) and entry["contract"],
            "namespace contract",
        )
    product_path = CURRENT_PATH.read_text()
    for phrase in (
        "prepare_delivery_v2",
        "ProviderInvocationReceipt",
        "observe_delivery",
        "productionImplementation: false",
        "provider_bound",
        "qualified_codec",
    ):
        need(phrase in product_path, f"current path omits: {phrase}")
    completed = subprocess.run(
        [sys.executable, "scripts/generate_context_compiler_module_docs.py", "--check"],
        cwd=ROOT,
    )
    need(completed.returncode == 0, "generated truth documents drifted")
    print(
        "context.compiler truth: OK (source identities; product closure remains partial)"
    )


if __name__ == "__main__":
    try:
        main()
    except Invalid as error:
        raise SystemExit(f"context.compiler truth: FAIL: {error}") from error
