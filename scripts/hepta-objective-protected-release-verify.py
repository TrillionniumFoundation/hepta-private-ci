#!/usr/bin/env python3
"""Check candidate receipt consistency using protected trusted verifier bytes.

Protected execution establishes verifier provenance. It does not authenticate
candidate-supplied receipt issuers or grant external acceptance or release.
"""

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

HEX40 = re.compile(r"[0-9a-f]{40}")


class ProtectedReleaseError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ProtectedReleaseError(message)


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ("git", *args),
        cwd=root,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout.strip()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_gate(trusted_root: Path) -> ModuleType:
    path = trusted_root / "scripts/hepta-objective-release-gate.py"
    require(path.is_file(), "trusted release-gate script is missing")
    spec = importlib.util.spec_from_file_location(
        "trusted_objective_release_gate", path
    )
    require(
        spec is not None and spec.loader is not None, "cannot load trusted release gate"
    )
    module = importlib.util.module_from_spec(spec)
    previous_dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous_dont_write_bytecode
    return module


def load_git_json(
    trusted_root: Path, candidate_sha: str, relative: str
) -> dict[str, Any]:
    """Read a regular JSON blob without checking out candidate-controlled files."""
    entry = git(trusted_root, "ls-tree", "-z", candidate_sha, "--", relative)
    metadata, separator, name = entry.partition("\t")
    fields = metadata.split()
    require(
        separator == "\t"
        and name == relative + "\0"
        and len(fields) == 3
        and fields[:2] == ["100644", "blob"]
        and HEX40.fullmatch(fields[2]) is not None,
        f"candidate data must be a regular Git blob: {relative}",
    )

    def unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            require(key not in result, f"duplicate JSON key in {relative}: {key}")
            result[key] = value
        return result

    value = json.loads(
        git(trusted_root, "cat-file", "blob", fields[2]), object_pairs_hook=unique
    )
    require(isinstance(value, dict), f"{relative} must contain a JSON object")
    return value


def verify(
    trusted_root: Path,
    candidate_root: Path | None,
    candidate_sha: str,
    output: Path,
    receipts_root: Path,
) -> dict[str, Any]:
    trusted_root = trusted_root.resolve()
    require(
        HEX40.fullmatch(candidate_sha) is not None,
        "candidate SHA must be full lowercase hexadecimal",
    )
    if candidate_root is None:
        # The protected checkout already fetched all repository branches and tags.
        # Inspect candidate objects as data; never check out or import their code.
        require(
            git(trusted_root, "cat-file", "-t", candidate_sha) == "commit",
            "candidate SHA must identify a commit in the trusted object database",
        )
        candidate_tree = git(trusted_root, "rev-parse", f"{candidate_sha}^{{tree}}")
    else:
        candidate_root = candidate_root.resolve()
        require(
            git(candidate_root, "rev-parse", "HEAD") == candidate_sha,
            "candidate checkout does not match the requested SHA",
        )
        candidate_tree = git(candidate_root, "rev-parse", "HEAD^{tree}")
        require(
            not git(candidate_root, "status", "--porcelain"),
            "candidate checkout is dirty",
        )
    require(HEX40.fullmatch(candidate_tree) is not None, "candidate tree is invalid")
    trusted_sha = git(trusted_root, "rev-parse", "HEAD")
    trusted_tree = git(trusted_root, "rev-parse", "HEAD^{tree}")
    require(
        not git(trusted_root, "status", "--porcelain"),
        "trusted verifier checkout is dirty",
    )

    gate = load_gate(trusted_root)
    trusted_policy_path = (
        trusted_root / "docs/modules/objective.compiler/RELEASE_POLICY.json"
    )
    policy_relative = "docs/modules/objective.compiler/RELEASE_POLICY.json"
    state_relative = "docs/modules/objective.compiler/CURRENT_STATE.json"
    # Receipts bind an existing candidate; storing them inside that candidate's
    # commit would require its commit hash to include a receipt naming itself.
    require(
        not receipts_root.is_symlink() and receipts_root.is_dir(),
        "receipt data must be an external directory, not a symlink",
    )
    receipts = receipts_root.resolve()
    require(
        (candidate_root is None or not receipts.is_relative_to(candidate_root))
        and not receipts.is_relative_to(trusted_root),
        "receipt data must be outside the candidate and trusted verifier checkouts",
    )

    trusted_policy = gate.load_json(trusted_policy_path)
    if candidate_root is None:
        candidate_policy = load_git_json(trusted_root, candidate_sha, policy_relative)
        state = load_git_json(trusted_root, candidate_sha, state_relative)
    else:
        candidate_policy = gate.load_json(candidate_root / policy_relative)
        state = gate.load_json(candidate_root / state_relative)
    require(
        gate.sha256_value(trusted_policy) == gate.sha256_value(candidate_policy),
        "candidate release policy differs from the protected trusted policy",
    )
    receipt_files = [
        receipts / row["fileName"] for row in gate.validate_policy(trusted_policy)
    ]
    require(
        all(path.is_file() and not path.is_symlink() for path in receipt_files),
        "every receipt must be a regular file in the external receipt directory",
    )
    readiness = gate.release_verify(
        state,
        trusted_policy,
        receipts,
        candidate_sha,
        candidate_tree,
    )
    require(
        readiness.get("releaseGranted") is False
        and readiness.get("releaseTruth") == trusted_policy["sourceTruthBeforeRelease"]
        and readiness.get("receiptAuthenticityVerified") is False,
        "receipt consistency verifier must not grant external acceptance or release",
    )
    envelope = {
        "schema": "hepta.objective-protected-release-readiness.v2",
        "schemaVersion": 2,
        "module": "objective.compiler",
        "candidateCommit": candidate_sha,
        "candidateTree": candidate_tree,
        "trustedVerifierCommit": trusted_sha,
        "trustedVerifierTree": trusted_tree,
        "trustedVerifierDigest": sha256_file(
            trusted_root / "scripts/hepta-objective-release-gate.py"
        ),
        "trustedPolicyDigest": gate.sha256_value(trusted_policy),
        "candidateCodeExecuted": False,
        "candidateDataSource": (
            "git_object_database" if candidate_root is None else "checkout"
        ),
        "receiptDataSource": "external_directory",
        "receiptFilesSha256": {path.name: sha256_file(path) for path in receipt_files},
        "receiptAuthenticityVerified": False,
        "externalAuthorityVerification": "required",
        "releaseGranted": False,
        "releaseReadiness": readiness,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(envelope, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return envelope


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trusted-root", type=Path, required=True)
    candidate = parser.add_mutually_exclusive_group(required=True)
    candidate.add_argument("--candidate-root", type=Path)
    candidate.add_argument("--candidate-git-objects", action="store_true")
    parser.add_argument("--candidate-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--receipts-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = verify(
            args.trusted_root,
            args.candidate_root,
            args.candidate_sha,
            args.output,
            args.receipts_root,
        )
    except (
        ProtectedReleaseError,
        OSError,
        subprocess.CalledProcessError,
        ValueError,
    ) as error:
        raise SystemExit(f"FAIL_HEPTA_OBJECTIVE_PROTECTED_RELEASE: {error}") from error
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
