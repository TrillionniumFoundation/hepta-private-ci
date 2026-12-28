#!/usr/bin/env python3
"""Read-only content and ancestry checks for explicitly listed retention candidates."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


INPUT_SCHEMA = "hepta.branch-retention-input.v1"
OUTPUT_SCHEMA = "hepta.branch-retention-review.v1"
DEFAULT_PROTECTED_BRANCHES = frozenset(
    {
        "ci/artifact-family-budget-7038",
        "ci/artifact-new-object-budget-7038",
        "fix/agentd-provider-capacity-7038",
        "fix/appserver-plugin-owner-retirement-7038",
        "fix/hepta-archive-repo-root-758fa3df",
        "fix/hepta-package-entrypoint-758fa3df",
    }
)


class AuditError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def require(condition, code, message):
    if not condition:
        raise AuditError(code, message)


def branch_name(ref):
    if ref.startswith("refs/heads/"):
        return ref[len("refs/heads/") :]
    if ref.startswith("refs/remotes/"):
        parts = ref[len("refs/remotes/") :].split("/", 1)
        return parts[1] if len(parts) == 2 else ""
    return ""


class Repository:
    READ_COMMANDS = frozenset(
        {"rev-parse", "for-each-ref", "cat-file", "rev-list", "ls-tree", "merge-base"}
    )

    def __init__(self, path):
        self.path = str(Path(path).resolve(strict=True))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_SYSTEM=os.devnull,
            GIT_GRAFT_FILE=os.devnull,
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_NO_LAZY_FETCH="1",
            GIT_ALLOW_PROTOCOL="",
            GIT_TERMINAL_PROMPT="0",
            GIT_OPTIONAL_LOCKS="0",
        )
        require(
            self.text("rev-parse", "--is-shallow-repository") == "false",
            "shallow_repository",
            "A complete local commit graph is required; no fetch is performed.",
        )
        object_format = self.text("rev-parse", "--show-object-format")
        require(object_format in {"sha1", "sha256"}, "object_format", object_format)
        self.oid_length = 40 if object_format == "sha1" else 64
        self.ancestor_cache = {}

    def run(self, command, *args, allowed=(0,)):
        require(command in self.READ_COMMANDS, "write_command_denied", command)
        result = subprocess.run(
            [
                "git",
                "--no-replace-objects",
                "-c",
                "core.fsmonitor=false",
                "-c",
                "advice.graftFileDeprecated=false",
                "-C",
                self.path,
                command,
                *args,
            ],
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        require(
            result.returncode in allowed,
            "git_read_failed",
            f"{command}: {os.fsdecode(result.stderr).strip()[:2000]}",
        )
        return result.stdout

    def text(self, command, *args, allowed=(0,)):
        return os.fsdecode(self.run(command, *args, allowed=allowed)).strip()

    def oid(self, value):
        require(
            isinstance(value, str)
            and re.fullmatch(r"[0-9a-f]{" + str(self.oid_length) + r"}", value),
            "invalid_oid",
            "Use a full lowercase object ID; revisions and abbreviated IDs are rejected.",
        )
        return value

    def commit(self, value):
        value = self.oid(value)
        require(self.text("cat-file", "-t", value) == "commit", "not_commit", value)
        return value

    def tree(self, commit):
        return self.text("rev-parse", f"{commit}^{{tree}}")

    def ancestors(self, commit):
        if commit not in self.ancestor_cache:
            self.ancestor_cache[commit] = set(
                self.text("rev-list", commit).splitlines()
            )
        return self.ancestor_cache[commit]

    def refs(self):
        raw = self.run(
            "for-each-ref",
            "--format=%(refname)%00%(objectname)%00%(objecttype)%00%(symref)",
            "refs/heads/",
            "refs/remotes/",
        )
        result = {}
        for line in raw.splitlines():
            ref, head, kind, symbolic = map(os.fsdecode, line.split(b"\0"))
            result[ref] = {"head": head, "type": kind, "symbolic_target": symbolic}
        return result

    def entries(self, commit):
        result = {}
        for record in self.run(
            "ls-tree", "-r", "-t", "-z", "--full-tree", commit
        ).split(b"\0"):
            if record:
                metadata, path = record.split(b"\t", 1)
                mode, kind, oid = map(os.fsdecode, metadata.split())
                result[os.fsdecode(path)] = {"mode": mode, "type": kind, "oid": oid}
        return result


def check_manifest(data):
    require(
        isinstance(data, dict), "invalid_manifest", "The manifest must be an object."
    )
    allowed = {"schema", "ref_prefix", "main_ref", "protected_branches", "candidates"}
    require(
        not data.keys() - allowed, "unknown_manifest_fields", str(data.keys() - allowed)
    )
    require(data.get("schema") == INPUT_SCHEMA, "schema", "Unexpected input schema.")
    prefix = data.get("ref_prefix", "refs/remotes/origin/")
    require(
        isinstance(prefix, str)
        and re.fullmatch(r"refs/heads/|refs/remotes/[^/]+/", prefix),
        "ref_prefix",
        "Select one complete local or remote branch namespace.",
    )
    main_ref = data.get("main_ref", prefix + "main")
    require(
        isinstance(main_ref, str) and branch_name(main_ref),
        "main_ref",
        "Use a full branch ref.",
    )
    extra = data.get("protected_branches", [])
    require(
        isinstance(extra, list)
        and all(isinstance(x, str) and x and not x.startswith("refs/") for x in extra),
        "protected_branches",
        "Additional protections must be unqualified full branch names.",
    )
    candidates = data.get("candidates")
    require(
        isinstance(candidates, list) and 1 <= len(candidates) <= 64,
        "candidates",
        "Supply between 1 and 64 explicit candidates.",
    )
    require(
        all(isinstance(row, dict) for row in candidates),
        "candidates",
        "Candidates must be objects.",
    )
    names = [row.get("ref") for row in candidates]
    require(
        all(isinstance(name, str) for name in names) and len(set(names)) == len(names),
        "candidate_refs",
        "Candidate refs must be explicit and unique.",
    )
    return prefix, main_ref, DEFAULT_PROTECTED_BRANCHES | frozenset(extra), candidates


def endpoint_proof(repo, main, head, row, main_entries):
    bases = repo.text("merge-base", "--all", main, head, allowed=(0, 1)).splitlines()
    require(
        len(bases) == 1,
        "merge_base_count",
        f"Expected one merge base; found {len(bases)}.",
    )
    base = bases[0]
    if "expected_merge_base" in row:
        require(
            repo.oid(row["expected_merge_base"]) == base, "merge_base_changed", base
        )
    before = {p: e for p, e in repo.entries(base).items() if e["type"] != "tree"}
    after = {p: e for p, e in repo.entries(head).items() if e["type"] != "tree"}
    changes = []
    for path in sorted(before.keys() | after.keys()):
        if before.get(path) == after.get(path):
            continue
        expected = after.get(path)
        actual = main_entries.get(path)
        require(
            expected == actual,
            "postimage_not_in_main",
            f"{path!r}: candidate postimage {expected!r}; main entry {actual!r}",
        )
        changes.append(
            {
                "path": path,
                "base": before.get(path),
                "candidate": expected,
                "main": actual,
            }
        )
    return {
        "merge_base": base,
        "changed_path_count": len(changes),
        "postimages": changes,
    }


def audit(repo_path, main_sha, manifest):
    prefix, main_ref, protected_names, candidates = check_manifest(manifest)
    repo = Repository(repo_path)
    main = repo.commit(main_sha)
    initial_refs = repo.refs()
    require(
        main_ref in initial_refs and not initial_refs[main_ref]["symbolic_target"],
        "main_ref_missing",
        main_ref,
    )
    require(initial_refs[main_ref]["head"] == main, "main_head_changed", main_ref)
    main_history = repo.ancestors(main)
    protected = {
        ref: entry
        for ref, entry in initial_refs.items()
        if not entry["symbolic_target"]
        and (
            ref == main_ref
            or branch_name(ref) == "main"
            or "hia" in branch_name(ref).casefold()
            or branch_name(ref) in protected_names
        )
    }
    accepted, rejected = [], []
    main_entries = None
    for row in candidates:
        try:
            kind, ref = row.get("kind"), row["ref"]
            allowed = {"kind", "ref", "head"}
            if kind == "historical_same_tree":
                allowed |= {"witness", "expected_tree"}
            elif kind == "endpoint_postimages":
                allowed |= {"expected_merge_base"}
            else:
                raise AuditError("candidate_kind", "Unknown candidate proof kind.")
            require(
                not row.keys() - allowed,
                "unknown_candidate_fields",
                str(row.keys() - allowed),
            )
            require(
                ref.startswith(prefix) and ref in initial_refs,
                "candidate_ref_missing",
                ref,
            )
            require(ref not in protected, "protected_candidate", ref)
            head = repo.commit(row.get("head"))
            require(not initial_refs[ref]["symbolic_target"], "symbolic_candidate", ref)
            require(initial_refs[ref]["head"] == head, "candidate_head_changed", ref)
            candidate_tree = repo.tree(head)
            if kind == "historical_same_tree":
                witness = repo.commit(row.get("witness"))
                require(witness in main_history, "witness_not_in_main", witness)
                require(candidate_tree == repo.tree(witness), "different_tree", ref)
                require(
                    repo.oid(row.get("expected_tree")) == candidate_tree,
                    "tree_changed",
                    ref,
                )
                proof = {
                    "witness": witness,
                    "witness_tree": candidate_tree,
                    "witness_is_main_ancestor": True,
                }
            else:
                if main_entries is None:
                    main_entries = repo.entries(main)
                proof = endpoint_proof(repo, main, head, row, main_entries)
            history = repo.ancestors(head)
            newly_protected = [
                name
                for name, entry in protected.items()
                if entry["head"] in history and entry["head"] not in main_history
            ]
            require(
                not newly_protected,
                "new_protected_ancestry",
                repr(sorted(newly_protected)),
            )
            coverage = [
                {
                    "ref": name,
                    "head": entry["head"],
                    "already_in_main": entry["head"] in main_history,
                }
                for name, entry in sorted(initial_refs.items())
                if name.startswith(prefix)
                and name not in protected
                and not entry["symbolic_target"]
                and entry["type"] == "commit"
                and entry["head"] in history
            ]
            accepted.append(
                {
                    "ref": ref,
                    "head": head,
                    "kind": kind,
                    "tree": candidate_tree,
                    "already_in_main": head in main_history,
                    "proof": proof,
                    "coverable_refs": coverage,
                }
            )
        except AuditError as error:
            rejected.append(
                {
                    "ref": row.get("ref"),
                    "head": row.get("head"),
                    "code": error.code,
                    "message": str(error),
                }
            )
    require(
        repo.refs() == initial_refs,
        "refs_changed_during_audit",
        "The branch inventory changed during validation; rerun with a fresh explicit input.",
    )
    snapshot = json.dumps(initial_refs, sort_keys=True, ensure_ascii=True).encode()
    return {
        "schema": OUTPUT_SCHEMA,
        "all_candidates_valid": not rejected,
        "read_only": True,
        "main_ref": main_ref,
        "main_sha": main,
        "main_tree": repo.tree(main),
        "ref_prefix": prefix,
        "ref_snapshot_sha256": hashlib.sha256(snapshot).hexdigest(),
        "default_protected_branches": sorted(DEFAULT_PROTECTED_BRANCHES),
        "additional_protected_branches": sorted(
            protected_names - DEFAULT_PROTECTED_BRANCHES
        ),
        "protected_refs": [
            {"ref": ref, "head": row["head"]} for ref, row in sorted(protected.items())
        ],
        "validated_candidates": accepted,
        "rejected_candidates": rejected,
        "coverage_semantics": (
            "Commit ancestry only; no claim that every historical feature is active or tested."
        ),
        "deletion_authorized": False,
        "live_remote_refs_checked": False,
        "cleanup_requirement": (
            "After separate review and history retention, independently verify that current main "
            "contains every deleted ref's exact head. Recheck live remote refs and protections "
            "immediately before deletion; this content preflight does not authorize deletion."
        ),
    }


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_json_key", key)
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--main-sha", required=True)
    parser.add_argument(
        "--candidates",
        required=True,
        help="Explicit JSON manifest; output is JSON on stdout.",
    )
    args = parser.parse_args()
    try:
        manifest = json.loads(
            Path(args.candidates).read_text(encoding="utf-8"),
            object_pairs_hook=unique_object,
        )
        result = audit(args.repo, args.main_sha, manifest)
        code = 0 if result["all_candidates_valid"] else 1
    except (AuditError, OSError, ValueError) as error:
        result = {
            "schema": OUTPUT_SCHEMA,
            "all_candidates_valid": False,
            "deletion_authorized": False,
            "error": {
                "code": getattr(error, "code", "input_or_io_error"),
                "message": str(error),
            },
        }
        code = 2
    json.dump(result, sys.stdout, indent=2, ensure_ascii=True)
    sys.stdout.write("\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
