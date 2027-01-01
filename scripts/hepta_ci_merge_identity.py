#!/usr/bin/env python3
"""Keep an immutable PR event identity separate from final base freshness.

These read-only checks identify the architecture candidate and its current base.
They do not grant runtime, selection, deployment, or Git write authority.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote

SHA = re.compile(r"[0-9a-f]{40}\Z")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], stderr=subprocess.PIPE, text=True, timeout=30
    ).strip()


def api(endpoint: str) -> dict:
    response = subprocess.check_output(
        ["gh", "api", "--method", "GET", endpoint],
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
    )
    value = json.loads(response)
    if not isinstance(value, dict):
        raise ValueError("GitHub response is not an object")
    return value


def verify_event_merge(
    commit: dict, *, event_sha: str, base: str, source: str, expected_tree: str
) -> None:
    if commit.get("sha") != event_sha:
        raise ValueError("merge object differs from the immutable event SHA")
    parents = commit.get("parents")
    if not isinstance(parents, list) or len(parents) != 2:
        raise ValueError("event merge must have exactly two parents")
    if any(not isinstance(parent, dict) for parent in parents):
        raise ValueError("event merge parents are malformed")
    if [parent.get("sha") for parent in parents] != [base, source]:
        raise ValueError("event merge ordered parents differ from event base/source")
    tree = commit.get("tree")
    if not isinstance(tree, dict) or tree.get("sha") != expected_tree:
        raise ValueError("event merge tree differs from the recomputed merge tree")


def verify_current_base(ref: dict, *, base_ref: str, base: str) -> None:
    if ref.get("ref") != f"refs/heads/{base_ref}":
        raise ValueError("current base response names a different branch")
    obj = ref.get("object")
    if not isinstance(obj, dict) or obj.get("type") != "commit":
        raise ValueError("current base ref does not identify a commit")
    if obj.get("sha") != base:
        raise ValueError("current base differs from the immutable event base")


def execute(args: argparse.Namespace, record: dict) -> None:
    if args.event_name != "pull_request":
        raise ValueError("an explicit pull_request event is required")
    if REPOSITORY.fullmatch(args.repository) is None or args.pr_number <= 0:
        raise ValueError("invalid event repository or pull-request number")
    for name in ("event_merge_sha", "base_sha", "source_sha"):
        if SHA.fullmatch(getattr(args, name)) is None:
            raise ValueError(f"invalid {name}")

    if args.mode == "event":
        # Resolve the immutable object directly. Never substitute a moving PR ref.
        commit = api(f"repos/{args.repository}/git/commits/{args.event_merge_sha}")
        record["observed_merge"] = {
            key: commit.get(key) for key in ("sha", "parents", "tree")
        }
        tree = git("merge-tree", "--write-tree", args.base_sha, args.source_sha)
        if SHA.fullmatch(tree) is None:
            raise ValueError("merge-tree did not return one exact tree SHA")
        record["expected_tree"] = tree
        verify_event_merge(
            commit,
            event_sha=args.event_merge_sha,
            base=args.base_sha,
            source=args.source_sha,
            expected_tree=tree,
        )
        with args.github_env.open("a", encoding="utf-8") as stream:
            stream.write(f"GITHUB_PROSPECTIVE_MERGE_SHA={args.event_merge_sha}\n")
            stream.write(f"GITHUB_PROSPECTIVE_MERGE_TREE={tree}\n")
        record["event_identity_verified"] = True
        record["current_base_checked"] = False
    else:
        # This runs in the final fan-in, independently of scope or tree reuse.
        git("check-ref-format", f"refs/heads/{args.base_ref}")
        ref = api(
            f"repos/{args.repository}/git/ref/heads/{quote(args.base_ref, safe='/')}"
        )
        record["observed_current_ref"] = {
            key: ref.get(key) for key in ("ref", "object")
        }
        verify_current_base(ref, base_ref=args.base_ref, base=args.base_sha)
        record["current_base_matches_event"] = True
        if args.qualification_result != "success":
            raise ValueError("both exact-candidate lanes must succeed")
        record["architecture_gate_eligible"] = True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("event", "current-base"))
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr-number", required=True, type=int)
    parser.add_argument("--event-name", required=True)
    parser.add_argument("--event-merge-sha", required=True)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--base-ref")
    parser.add_argument("--qualification-result")
    parser.add_argument("--github-env", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    record = {
        "schema_version": 1,
        "evidence_type": (
            "event_merge_identity" if args.mode == "event" else "current_base_freshness"
        ),
        "repository": args.repository,
        "pr_number": args.pr_number,
        "event_name": args.event_name,
        "event_merge_sha": args.event_merge_sha,
        "base_sha": args.base_sha,
        "source_sha": args.source_sha,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "status": "running",
    }
    if args.mode == "current-base":
        record.update(
            base_ref=args.base_ref,
            qualification_result=args.qualification_result,
            current_base_matches_event=False,
            architecture_gate_eligible=False,
        )
    else:
        record.update(event_identity_verified=False, current_base_checked=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Preserve prior attempts: an existing receipt is never overwritten.
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, sort_keys=True)
        stream.write("\n")
    status = 1
    try:
        if args.mode == "event" and args.github_env is None:
            raise ValueError(
                "event verification requires the workflow environment file"
            )
        if args.mode == "current-base" and (
            not args.base_ref or not args.qualification_result
        ):
            raise ValueError(
                "final freshness requires base ref and qualification result"
            )
        execute(args, record)
        record["status"] = "passed"
        status = 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        record["status"] = "failed"
        record["error_type"] = type(error).__name__
        record["error"] = str(error)
    record["finished_at"] = datetime.now(timezone.utc).isoformat()
    args.output.write_text(json.dumps(record, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(record, sort_keys=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
