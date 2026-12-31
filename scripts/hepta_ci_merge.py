#!/usr/bin/env python3
"""Freeze the current prospective merge of an unchanged PR source.

A fast-forwarded base is qualified as a new exact input. The old event base
remains in the record. Identity admission is not test or merge authority.
An immutable event merge may lag the live base; that exact event can anchor a
fresh deterministic candidate, never a claim that the stale GitHub tree passed.
"""

import argparse
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote

if __package__:
    from . import hepta_ci_history as history
else:
    import hepta_ci_history as history


class LiveReferencesChanged(ValueError):
    """A fully read final snapshot differs from the prepared input identities."""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_sha(value):
    require(
        isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value),
        "merge identities must be exact SHA-1 values",
    )
    return value


def api(path):
    raw = subprocess.check_output(
        ["gh", "api", "--method", "GET", path],
        stderr=subprocess.PIPE,
        text=True,
        timeout=60,
    )
    require(len(raw) <= 2_000_000, "GitHub identity response exceeds its bound")
    result = json.loads(raw)
    require(isinstance(result, dict), "GitHub identity response is not an object")
    return result


def ref_commit(value, expected_ref):
    require(value.get("ref") == expected_ref, "GitHub reference name differs")
    obj = value.get("object")
    require(isinstance(obj, dict), "GitHub reference object is missing")
    require(obj.get("type") == "commit", "GitHub reference is not a commit")
    return exact_sha(obj.get("sha"))


def materialize_tree(repository, tree, environment):
    """Fetch missing blobs of this exact tree without making history shallow."""
    listing = subprocess.check_output(
        ["git", "--no-replace-objects", "ls-tree", "-rz", tree],
        cwd=repository,
        env=environment,
        stderr=subprocess.PIPE,
    )
    blobs = set()
    for row in listing.split(b"\0"):
        if row:
            metadata, _ = row.split(b"\t", 1)
            _, kind, sha = metadata.split()
            if kind == b"blob":
                blobs.add(sha.decode())
    requests = "\n".join(sorted(blobs)) + "\n" if blobs else ""

    def missing():
        checked = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "--batch-check"],
            input=requests,
            cwd=repository,
            env={**environment, "GIT_NO_LAZY_FETCH": "1"},
            stderr=subprocess.PIPE,
            text=True,
        ).splitlines()
        require(len(checked) == len(blobs), "tree blob inventory is incomplete")
        absent = []
        for expected, line in zip(sorted(blobs), checked):
            fields = line.split()
            require(fields and fields[0] == expected, "tree blob identity differs")
            if fields == [expected, "missing"]:
                absent.append(expected)
            else:
                require(
                    len(fields) == 3 and fields[1] == "blob",
                    "tree member is not an available blob",
                )
        return absent

    absent = missing()
    for offset in range(0, len(absent), 256):
        history.git(
            repository,
            "fetch",
            "--no-tags",
            "--no-recurse-submodules",
            "--no-filter",
            "origin",
            *absent[offset : offset + 256],
            environment=environment,
        )
    require(not missing(), "prospective tree still has missing blobs")
    return {"tree_blobs": len(blobs), "missing_blobs_fetched": len(absent)}


def qualify_merge(
    repository,
    *,
    repository_name,
    pr_number,
    source,
    event_base,
    base_ref,
    record,
    event_merge=None,
    read_api=api,
    prepare_history=history.prepare,
):
    record.update(
        schema_version=1,
        evidence_type="prospective_merge_identity_only",
        exact_merge_identity_match=False,
        prospective_identity_verified=False,
        native_tests_executed=False,
        merge_authority=False,
        phase="inputs",
    )
    exact_sha(source)
    exact_sha(event_base)
    if event_merge is not None:
        exact_sha(event_merge)
    require(
        isinstance(repository_name, str)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", repository_name)
        and repository_name.split("/")[1] not in {".", ".."},
        "invalid repository identity",
    )
    require(type(pr_number) is int and pr_number > 0, "invalid pull request number")
    require(isinstance(base_ref, str) and base_ref, "missing event base reference")
    history.git(repository, "check-ref-format", "refs/heads/" + base_ref)
    require(
        history.git(repository, "rev-parse", "HEAD") == source,
        "source checkout differs",
    )
    require(
        not history.git(repository, "status", "--porcelain", "--untracked-files=no"),
        "source checkout has tracked changes",
    )
    record.update(
        repository=repository_name,
        pr_number=pr_number,
        source_sha=source,
        event_base_sha=event_base,
        event_base_ref=base_ref,
        event_merge_sha=event_merge,
        phase="live_references",
    )
    prefix = "repos/" + repository_name + "/git/"
    actual_source = ref_commit(
        read_api(prefix + f"ref/pull/{pr_number}/head"), f"refs/pull/{pr_number}/head"
    )
    require(
        actual_source == source, "pull request source advanced; a new event is required"
    )
    base = ref_commit(
        read_api(prefix + "ref/heads/" + quote(base_ref, safe="/")),
        "refs/heads/" + base_ref,
    )
    merge = ref_commit(
        read_api(prefix + f"ref/pull/{pr_number}/merge"), f"refs/pull/{pr_number}/merge"
    )
    live_before = {"source_sha": actual_source, "base_sha": base, "merge_sha": merge}
    record["live_references_before"] = live_before
    observed = read_api(prefix + "commits/" + merge)
    require(observed.get("sha") == merge, "GitHub merge commit identity differs")
    parents = observed.get("parents")
    require(
        isinstance(parents, list)
        and len(parents) == 2
        and all(isinstance(parent, dict) for parent in parents),
        "GitHub prospective merge must have exactly two parents",
    )
    parent_shas = [exact_sha(parent.get("sha")) for parent in parents]
    record.update(
        base_sha=base, github_merge_sha=merge, github_merge_parents=parent_shas
    )
    current_merge = parent_shas == [base, source]
    refresh_from_event = (
        not current_merge
        and merge == event_merge
        and parent_shas == [event_base, source]
        and base != event_base
    )
    require(
        current_merge or refresh_from_event,
        "live base/source and merge parents differ",
    )
    tree_record = observed.get("tree")
    require(isinstance(tree_record, dict), "GitHub prospective merge tree is missing")
    tree = exact_sha(tree_record.get("sha"))
    record.update(
        github_merge_tree=tree,
        github_merge_matches_live_base=current_merge,
        refresh_from_event_merge=refresh_from_event,
        base_refreshed=base != event_base,
        phase="history",
    )
    prepare_history(repository, [source, event_base, base, merge], full_history=True)
    require(
        history.git(repository, "rev-parse", "--is-shallow-repository") == "false",
        "qualification history remains shallow",
    )
    for commit in (source, event_base, base, merge):
        require(
            history.git(repository, "cat-file", "-t", commit) == "commit",
            "input is not a commit",
        )
    ancestry = subprocess.run(
        [
            "git",
            "--no-replace-objects",
            "merge-base",
            "--is-ancestor",
            event_base,
            base,
        ],
        cwd=repository,
        capture_output=True,
        check=False,
    )
    require(
        ancestry.returncode == 0, "base update is not a fast-forward of the event base"
    )
    raw_commit = history.git(repository, "cat-file", "-p", merge).split("\n\n", 1)[0]
    actual_parents = [
        line[7:] for line in raw_commit.splitlines() if line.startswith("parent ")
    ]
    require(actual_parents == parent_shas, "fetched merge parents differ")
    require(raw_commit.splitlines()[0] == "tree " + tree, "fetched merge tree differs")
    environment = history.fetch_environment(repository)
    record["phase"] = "deterministic_tree"
    expected_tree = history.git(
        repository, "merge-tree", "--write-tree", base, source, environment=environment
    )
    record["expected_tree"] = expected_tree
    observed_expected_tree = history.git(
        repository,
        "merge-tree",
        "--write-tree",
        parent_shas[0],
        source,
        environment=environment,
    )
    record["github_merge_expected_tree"] = observed_expected_tree
    require(
        tree == observed_expected_tree,
        "GitHub merge tree differs from the deterministic merge",
    )
    record["phase"] = "tree_availability"
    record.update(materialize_tree(repository, expected_tree, environment))
    require(
        history.git(repository, "rev-parse", "HEAD") == source, "source checkout moved"
    )
    require(
        not history.git(repository, "status", "--porcelain", "--untracked-files=no"),
        "source changed during merge preparation",
    )
    record["phase"] = "live_references_recheck"
    live_after = {
        "source_sha": ref_commit(
            read_api(prefix + f"ref/pull/{pr_number}/head"),
            f"refs/pull/{pr_number}/head",
        ),
        "base_sha": ref_commit(
            read_api(prefix + "ref/heads/" + quote(base_ref, safe="/")),
            "refs/heads/" + base_ref,
        ),
        "merge_sha": ref_commit(
            read_api(prefix + f"ref/pull/{pr_number}/merge"),
            f"refs/pull/{pr_number}/merge",
        ),
    }
    record["live_references_after"] = live_after
    if live_after != live_before:
        raise LiveReferencesChanged(
            "live references changed during merge preparation; a fresh snapshot is required"
        )
    record.update(
        phase="verified",
        exact_merge_identity_match=current_merge,
        prospective_identity_verified=True,
        qualification_basis=(
            "github_current_merge"
            if current_merge
            else "immutable_event_merge_with_refreshed_base"
        ),
    )
    return record


def qualify_with_base_retries(repository, *, record, record_path, **inputs):
    """Retry a moving base with fresh qualification, retaining rejected attempts."""
    failed_attempts = []
    previous_bases = []
    prepare_history = inputs.pop("prepare_history", history.prepare)
    for attempt in range(1, 4):
        current = {"retry_base_ancestors": list(previous_bases)}

        def prepare(repository, commits, *, full_history):
            prepare_history(
                repository,
                list(dict.fromkeys([*commits, *previous_bases])),
                full_history=full_history,
            )
            for previous_base in previous_bases:
                ancestry = subprocess.run(
                    [
                        "git",
                        "--no-replace-objects",
                        "merge-base",
                        "--is-ancestor",
                        previous_base,
                        current["base_sha"],
                    ],
                    cwd=repository,
                    capture_output=True,
                    check=False,
                )
                require(
                    ancestry.returncode == 0,
                    "base rewound across qualification attempts",
                )

        try:
            qualify_merge(repository, record=current, prepare_history=prepare, **inputs)
        except (
            ValueError,
            KeyError,
            TypeError,
            OSError,
            subprocess.SubprocessError,
        ) as error:
            current["error_type"] = type(error).__name__
            directory = record_path.parent / (record_path.name + ".attempts")
            directory.mkdir(parents=True, exist_ok=True)
            receipt = directory / f"attempt-{attempt}.json"
            diagnostic = {
                "schema_version": 1,
                "evidence_type": "diagnostic_only",
                "diagnostic_kind": "rejected_prospective_merge_attempt",
                "attempt": attempt,
                "native_tests_executed": False,
                "merge_authority": False,
                "identity_record": current,
            }
            with receipt.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(diagnostic, indent=2) + "\n")
            failed_attempts.append(
                {
                    "attempt": attempt,
                    "receipt": receipt.relative_to(record_path.parent).as_posix(),
                    "identity_record": dict(current),
                }
            )
            record.clear()
            record.update(
                current,
                qualification_attempt_count=attempt,
                failed_qualification_attempts=list(failed_attempts),
            )
            before = current.get("live_references_before", {})
            after = current.get("live_references_after", {})
            if not (
                isinstance(error, LiveReferencesChanged)
                and attempt < 3
                and before.get("source_sha") == inputs["source"]
                and after.get("source_sha") == inputs["source"]
                and before.get("base_sha") != after.get("base_sha")
            ):
                raise
            previous_bases = list(
                dict.fromkeys([*previous_bases, before["base_sha"], after["base_sha"]])
            )
        else:
            record.clear()
            record.update(
                current,
                qualification_attempt_count=attempt,
                failed_qualification_attempts=list(failed_attempts),
            )
            return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr-number", type=int, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--event-base", required=True)
    parser.add_argument("--event-merge")
    parser.add_argument("--base-ref", required=True)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--github-env", type=Path, required=True)
    parser.add_argument("--github-output", type=Path, required=True)
    args = parser.parse_args()
    record = {}
    try:
        qualify_with_base_retries(
            Path.cwd(),
            record_path=args.record,
            repository_name=args.repository,
            pr_number=args.pr_number,
            source=args.source,
            event_base=args.event_base,
            event_merge=args.event_merge,
            base_ref=args.base_ref,
            record=record,
        )
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        subprocess.SubprocessError,
    ) as error:
        record.update(
            exact_merge_identity_match=False,
            prospective_identity_verified=False,
            error_type=type(error).__name__,
        )
        raise SystemExit(
            "prospective merge identity qualification failed: "
            + record.get("phase", "inputs")
        ) from None
    finally:
        args.record.parent.mkdir(parents=True, exist_ok=True)
        args.record.write_text(json.dumps(record, indent=2) + "\n")
    with args.github_env.open("a", encoding="utf-8") as stream:
        stream.write("BASE_SHA=" + record["base_sha"] + "\n")
        stream.write(
            "HEPTA_CI_BASE_REFRESHED=" + str(record["base_refreshed"]).lower() + "\n"
        )
        stream.write(
            "GITHUB_PROSPECTIVE_MERGE_SHA=" + record["github_merge_sha"] + "\n"
        )
        stream.write(
            "GITHUB_PROSPECTIVE_MERGE_TREE=" + record["github_merge_tree"] + "\n"
        )
    with args.github_output.open("a", encoding="utf-8") as stream:
        stream.write("base_sha=" + record["base_sha"] + "\n")
        stream.write("expected_tree=" + record["expected_tree"] + "\n")
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    main()
