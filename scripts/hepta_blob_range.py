#!/usr/bin/env python3
"""Bind blob-size checks to the exact checked-out pull-request merge."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess


def git(repository, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-c", "protocol.allow=never", *args],
        cwd=repository,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        stderr=subprocess.PIPE,
        text=True,
        timeout=120,
    ).strip()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def select_range(repository, *, event, event_base, source, tested):
    for value in (event_base, source, tested):
        require(
            isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value),
            "comparison identities must be exact commit hashes",
        )
        require(git(repository, "cat-file", "-t", value) == "commit", "not a commit")
    require(git(repository, "rev-parse", "HEAD") == tested, "checkout identity differs")
    require(not git(repository, "status", "--porcelain"), "checkout is not clean")
    record = {
        "schema_version": 1,
        "event": event,
        "event_base_sha": event_base,
        "source_sha": source,
        "tested_sha": tested,
        "base_sha": event_base,
        "head_sha": source,
        "base_refreshed": False,
    }
    if event == "push":
        require(tested == source, "push checkout differs from pushed commit")
        return record

    require(event == "pull_request", "unsupported comparison event")
    require(
        git(repository, "rev-parse", "--is-shallow-repository") == "false",
        "pull-request comparison requires complete history",
    )
    header = git(repository, "cat-file", "commit", tested).split("\n\n", 1)[0]
    parents = [line[7:] for line in header.splitlines() if line.startswith("parent ")]
    require(len(parents) == 2 and parents[1] == source, "merge source parent differs")
    base = parents[0]
    git(repository, "merge-base", "--is-ancestor", event_base, base)
    expected_tree = git(repository, "merge-tree", "--write-tree", base, source)
    require(
        header.splitlines()[0] == "tree " + expected_tree,
        "checked-out merge differs from the deterministic merge tree",
    )
    record.update(
        base_sha=base,
        head_sha=tested,
        base_refreshed=base != event_base,
        merge_parents=parents,
        merge_tree=expected_tree,
    )
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", required=True)
    parser.add_argument("--event-base", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--tested", required=True)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--github-output", type=Path, required=True)
    args = parser.parse_args()
    try:
        record = select_range(
            Path.cwd(),
            event=args.event,
            event_base=args.event_base,
            source=args.source,
            tested=args.tested,
        )
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        args.record.parent.mkdir(parents=True, exist_ok=True)
        args.record.write_text(
            json.dumps({"qualified": False, "error_type": type(error).__name__}) + "\n"
        )
        raise SystemExit("blob comparison identity qualification failed") from None
    record["qualified"] = True
    args.record.parent.mkdir(parents=True, exist_ok=True)
    args.record.write_text(json.dumps(record, indent=2) + "\n")
    with args.github_output.open("a", encoding="utf-8") as stream:
        stream.write("base=" + record["base_sha"] + "\n")
        stream.write("head=" + record["head_sha"] + "\n")
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    main()
