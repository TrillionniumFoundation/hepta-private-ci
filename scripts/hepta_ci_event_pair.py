#!/usr/bin/env python3
"""Verify an event-pair merge without substituting a platform merge's base.

The checked-out candidate always has the event's ordered base/source parents.
A platform merge is checked separately against its own recorded parents and
tree. A later platform base never supplies qualification for that later base.
Final current-base freshness remains a separate required workflow gate.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

if __package__:
    from .hepta_ci_merge_identity import REPOSITORY, SHA, git, verify_event_merge
else:
    from hepta_ci_merge_identity import REPOSITORY, SHA, git, verify_event_merge


def exact_git(*args: str) -> str:
    return git("--no-replace-objects", *args)


def read_commit(sha: str, run_git) -> dict:
    return {
        "sha": run_git("rev-parse", sha + "^{commit}"),
        "parents": [
            {"sha": parent}
            for parent in run_git("rev-list", "--parents", "-n", "1", sha).split()[1:]
        ],
        "tree": {"sha": run_git("rev-parse", sha + "^{tree}")},
    }


def verify_pair_candidate(
    *,
    event_sha: str,
    base: str,
    source: str,
    candidate_sha: str,
    candidate_tree: str,
    run_git=exact_git,
    observations: dict | None = None,
) -> dict:
    for value in (event_sha, base, source, candidate_sha, candidate_tree):
        if not isinstance(value, str) or SHA.fullmatch(value) is None:
            raise ValueError("event-pair inputs must be exact Git object SHAs")
    if run_git("rev-parse", "HEAD") != candidate_sha:
        raise ValueError("checked-out candidate differs from the exact tested SHA")
    expected_tree = run_git("merge-tree", "--write-tree", base, source)
    if observations is not None:
        observations["expected_tree"] = expected_tree
    if SHA.fullmatch(expected_tree) is None or candidate_tree != expected_tree:
        raise ValueError("candidate tree differs from the exact event-pair merge")
    candidate = read_commit(candidate_sha, run_git)
    if observations is not None:
        observations["candidate"] = candidate
    verify_event_merge(
        candidate,
        event_sha=candidate_sha,
        base=base,
        source=source,
        expected_tree=expected_tree,
    )

    # GITHUB_SHA is immutable for the run, but GitHub may have built that object
    # from a later main. Do not use that object's first parent as our test base.
    platform = read_commit(event_sha, run_git)
    if observations is not None:
        observations["platform_merge"] = platform
    parents = platform["parents"]
    if len(parents) != 2 or any(
        SHA.fullmatch(parent["sha"]) is None for parent in parents
    ):
        raise ValueError("platform merge must have exactly two commit parents")
    platform_base = parents[0]["sha"]
    if parents[1]["sha"] != source:
        raise ValueError("platform merge source differs from the event source")
    if (
        platform_base != base
        and run_git("merge-base", "--all", base, platform_base) != base
    ):
        raise ValueError("platform merge base is not the event base or its descendant")
    platform_tree = (
        expected_tree
        if platform_base == base
        else run_git("merge-tree", "--write-tree", platform_base, source)
    )
    if SHA.fullmatch(platform_tree) is None:
        raise ValueError("platform merge-tree did not return one exact tree SHA")
    verify_event_merge(
        platform,
        event_sha=event_sha,
        base=platform_base,
        source=source,
        expected_tree=platform_tree,
    )
    return {
        "candidate": candidate,
        "expected_tree": expected_tree,
        "platform_merge": platform,
        "platform_base_relation": (
            "same_base" if platform_base == base else "descendant_base"
        ),
        "platform_matches_event_pair": platform_base == base,
        "event_pair_verified": True,
        "current_base_checked": False,
    }


def verify_payload(event: dict, args) -> None:
    if not isinstance(event, dict):
        raise ValueError("event payload must be an object")
    repository = event.get("repository")
    pr = event.get("pull_request")
    if not isinstance(repository, dict) or not isinstance(pr, dict):
        raise ValueError("event payload lacks repository or pull request")
    if repository.get("full_name") != args.repository:
        raise ValueError("event payload repository differs from the workflow")
    if type(event.get("number")) is not int or event["number"] != args.pr_number:
        raise ValueError("event payload pull-request number differs from the workflow")
    if pr.get("number", args.pr_number) != args.pr_number:
        raise ValueError("event payload contains inconsistent pull-request numbers")
    base, source = pr.get("base"), pr.get("head")
    if not isinstance(base, dict) or not isinstance(source, dict):
        raise ValueError("event payload lacks exact base/source")
    if (base.get("sha"), source.get("sha"), base.get("ref")) != (
        args.base_sha,
        args.source_sha,
        args.base_ref,
    ):
        raise ValueError("event payload base/source/ref differs from the workflow")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr-number", required=True, type=int)
    parser.add_argument("--event-name", required=True)
    parser.add_argument("--event-merge-sha", required=True)
    parser.add_argument("--event-path", required=True, type=Path)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--base-ref", required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--candidate-sha", required=True)
    parser.add_argument("--candidate-tree", required=True)
    parser.add_argument("--github-env", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    record = {
        "schema_version": 1,
        "evidence_type": "event_pair_merge_identity",
        "merge_contract": "event-pair-v1",
        "repository": args.repository,
        "pr_number": args.pr_number,
        "event_name": args.event_name,
        "event_merge_sha": args.event_merge_sha,
        "base_sha": args.base_sha,
        "base_ref": args.base_ref,
        "source_sha": args.source_sha,
        "candidate_sha": args.candidate_sha,
        "candidate_tree": args.candidate_tree,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "event_pair_verified": False,
        "current_base_checked": False,
        "status": "running",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, sort_keys=True)
        stream.write("\n")
    status = 1
    try:
        if args.event_name != "pull_request":
            raise ValueError("an explicit pull_request event is required")
        if REPOSITORY.fullmatch(args.repository) is None or args.pr_number <= 0:
            raise ValueError("invalid event repository or pull-request number")
        if os.environ.get("GITHUB_SHA") != args.event_merge_sha:
            raise ValueError("platform object is not the workflow's fixed GITHUB_SHA")
        event = json.loads(args.event_path.read_text(encoding="utf-8"))
        verify_payload(event, args)
        record.update(
            verify_pair_candidate(
                event_sha=args.event_merge_sha,
                base=args.base_sha,
                source=args.source_sha,
                candidate_sha=args.candidate_sha,
                candidate_tree=args.candidate_tree,
                observations=record,
            )
        )
        with args.github_env.open("a", encoding="utf-8") as stream:
            stream.write("HEPTA_CI_MERGE_CONTRACT=event-pair-v1\n")
            stream.write(f"HEPTA_EVENT_PAIR_MERGE_SHA={args.candidate_sha}\n")
            stream.write(f"HEPTA_EVENT_PAIR_MERGE_TREE={args.candidate_tree}\n")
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
