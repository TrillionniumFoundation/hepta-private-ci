#!/usr/bin/env python3
"""Fetch exact comparison inputs without every historical branch and tag."""

import argparse
import base64
import os
from pathlib import Path
import re
import runpy
import subprocess


def git(repository, *arguments, environment=None):
    return subprocess.check_output(
        ["git", "--no-replace-objects", *arguments],
        cwd=repository,
        env=environment,
        stderr=subprocess.PIPE,
        text=True,
    ).strip()


def fetch_environment(repository):
    environment = os.environ.copy()
    # Auth exists only in the fetch process, never in argv or repository config.
    for key in tuple(environment):
        if key.startswith("GIT_TRACE") or key == "GIT_CURL_VERBOSE":
            del environment[key]
    token = environment.get("GH_TOKEN")
    if token:
        origin = git(repository, "remote", "get-url", "origin")
        expected = (
            environment.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
            + "/"
            + environment.get("GITHUB_REPOSITORY", "")
        )
        if origin.removesuffix(".git") != expected or not origin.startswith("https://"):
            raise ValueError("CI token requires the exact HTTPS event repository")
        count = int(environment.get("GIT_CONFIG_COUNT", "0"))
        authorization = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        environment[f"GIT_CONFIG_KEY_{count}"] = f"http.{origin}/.extraheader"
        environment[f"GIT_CONFIG_VALUE_{count}"] = (
            f"AUTHORIZATION: basic {authorization}"
        )
        environment["GIT_CONFIG_COUNT"] = str(count + 1)
    return environment


def snapshot_lacks_objects(repository, commit):
    objects = git(
        repository,
        "rev-list",
        "--objects",
        "--no-object-names",
        "--missing=print",
        "--max-count=1",
        commit,
    )
    return any(line.startswith("?") for line in objects.splitlines())


def prepare(repository, commits, *, full_history=False, with_blobs=False):
    commits = list(dict.fromkeys(commits))
    if not commits or any(
        re.fullmatch(r"[0-9a-f]{40}", commit) is None for commit in commits
    ):
        raise ValueError("comparison inputs must be exact SHA-1 commits")
    refetch = False
    if full_history:
        selected = commits
        if with_blobs:
            refetch = "true" == git(
                repository,
                "config",
                "--type=bool",
                "--default=false",
                "--get",
                "remote.origin.promisor",
            )
    else:
        selected = []
        for commit in commits:
            try:
                git(repository, "cat-file", "-e", f"{commit}^{{commit}}")
            except subprocess.CalledProcessError:
                selected.append(commit)
                continue
            if with_blobs and snapshot_lacks_objects(repository, commit):
                selected.append(commit)
                refetch = True
    if selected:
        arguments = ["fetch", "--no-tags", "--no-recurse-submodules"]
        arguments.append("--no-filter" if with_blobs else "--filter=blob:none")
        if refetch:
            # With an advertised commit already present, normal negotiation can
            # incorrectly rely on blobs deliberately omitted by a prior fetch.
            arguments.append("--refetch")
        if full_history:
            if git(repository, "rev-parse", "--is-shallow-repository") == "true":
                arguments.append("--unshallow")
        else:
            arguments.append("--depth=1")
        git(
            repository,
            *arguments,
            "origin",
            *selected,
            environment=fetch_environment(repository),
        )
    for commit in commits:
        if git(repository, "cat-file", "-t", commit) != "commit":
            raise ValueError("comparison input is not a commit object")


def prepare_scope(repository, commits):
    """Fetch bodies only when the unchanged scope selector needs an input graph."""
    if len(commits) != 2:
        raise ValueError("scope inputs require the exact head followed by the base")
    head, base = commits
    prepare(repository, commits)
    if git(repository, "rev-parse", "HEAD") != head:
        raise ValueError("scope inputs must start at the exact source checkout")
    records = subprocess.check_output(
        [
            "git",
            "--no-replace-objects",
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--name-only",
            "--no-renames",
            "-z",
            base,
            head,
            "--",
        ],
        cwd=repository,
        stderr=subprocess.PIPE,
    )
    paths = [path.decode("utf-8", "strict") for path in records.split(b"\0") if path]
    select = runpy.run_path(str(Path(__file__).with_name("hepta_ci_scope.py")))[
        "select"
    ]
    # Match include_input_scope's two existing exits. Full-repository and
    # native-only plans never read the old Cargo/embedded-input graph.
    needs_graph = not select(paths)["full_repo"] and any(
        not select([path])["native"] for path in paths
    )
    print(
        f"scope inputs: {len(paths)} changed paths; input graph required: {needs_graph}",
        flush=True,
    )
    if needs_graph:
        prepare(repository, commits, with_blobs=True)


def merge_input_commits(repository, commits):
    """Include recursive merge bases without fetching unrelated branch tips."""
    inputs = set(commits)
    pending = [tuple(commits)]
    examined = set()
    while pending:
        group = pending.pop()
        for index, left in enumerate(group):
            for right in group[index + 1 :]:
                pair = tuple(sorted((left, right)))
                if pair in examined:
                    continue
                examined.add(pair)
                bases = git(repository, "merge-base", "--all", *pair).splitlines()
                if not bases:
                    raise ValueError("qualification inputs have no merge base")
                inputs.update(bases)
                if len(bases) > 1:
                    pending.append(tuple(bases))
    return sorted(inputs)


def merge_blob_inputs(repository, commits):
    """Select changed file objects needed by three-way and recursive merges.

    Unchanged files are already in the exact source checkout. Raw, non-renaming
    tree comparisons do not need old file contents to select the changed paths.
    Added/deleted candidates are retained for the later real rename detection.
    """
    inputs = merge_input_commits(repository, commits)
    objects = set()
    for index, left in enumerate(inputs):
        for right in inputs[index + 1 :]:
            records = git(
                repository,
                "diff-tree",
                "-r",
                "--raw",
                "--no-abbrev",
                "--no-commit-id",
                "--no-renames",
                "--no-ext-diff",
                "--no-textconv",
                "-z",
                left,
                right,
            ).split("\0")
            if records[-1] == "":
                records.pop()
            if len(records) % 2:
                raise ValueError("invalid raw merge input records")
            for offset in range(0, len(records), 2):
                fields = records[offset].split()
                if len(fields) != 5 or not fields[0].startswith(":"):
                    raise ValueError("invalid raw merge input header")
                for mode, oid in (
                    (fields[0][1:], fields[2]),
                    (fields[1], fields[3]),
                ):
                    if mode in {"100644", "100755", "120000"}:
                        objects.add(oid)
                    elif mode not in {"000000", "160000"}:
                        raise ValueError("unsupported merge input mode")
    return objects


def map_blob_inputs(repository, source):
    """Use the unchanged verifier's reader and evidence-path interpretation."""
    verifier = runpy.run_path(str(repository / "scripts/hepta-implementation-maps.py"))
    candidate = {
        "commit": source,
        "tree": git(repository, "rev-parse", f"{source}^{{tree}}"),
    }
    objects = set()
    modules = verifier["load"]("docs/modules/MODULES.json")["modules"]
    for module in modules:
        row = verifier["load"](f"docs/modules/{module['id']}/IMPLEMENTATION_MAP.json")
        roots = verifier["resolve_source_roots"](repository, module)
        paths = verifier["evidence_paths"](row, roots)
        paths = sorted(set(paths + row.get("observedSourcePaths", [])))
        for path in paths:
            verifier["checked_source_path"](repository, path)
        for name in ("sourceBase", "observedAtHead"):
            if name not in row and name == "observedAtHead":
                continue
            identity = verifier["checked_identity"](row.get(name), candidate)
            for start in range(0, len(paths), 128):
                records = git(
                    repository,
                    "--literal-pathspecs",
                    "ls-tree",
                    "--full-tree",
                    "-z",
                    identity["commit"],
                    "--",
                    *paths[start : start + 128],
                )
                for record in records.split("\0"):
                    if not record:
                        continue
                    header, _ = record.split("\t", 1)
                    _, kind, oid = header.split()
                    if kind == "blob":
                        objects.add(oid)
    return objects


def materialize_blobs(repository, objects):
    """Fetch only the selected missing blob OIDs; never unfilter all history."""
    objects = sorted(set(objects))
    if any(re.fullmatch(r"[0-9a-f]{40}", oid) is None for oid in objects):
        raise ValueError("qualification blobs require exact object identities")
    environment = os.environ.copy()
    environment["GIT_NO_LAZY_FETCH"] = "1"
    missing = []
    for oid in objects:
        try:
            kind = git(repository, "cat-file", "-t", oid, environment=environment)
        except subprocess.CalledProcessError:
            missing.append(oid)
            continue
        if kind != "blob":
            raise ValueError("qualification file object is not a blob")
    print(f"qualification inputs: {len(missing)} missing selected blobs", flush=True)
    for start in range(0, len(missing), 128):
        batch = missing[start : start + 128]
        git(
            repository,
            "fetch",
            "--no-tags",
            "--no-recurse-submodules",
            "--no-filter",
            "origin",
            *batch,
            environment=fetch_environment(repository),
        )
        print(
            f"qualification inputs: fetched {start + len(batch)}/{len(missing)} blobs",
            flush=True,
        )
    for oid in missing:
        if git(repository, "cat-file", "-t", oid, environment=environment) != "blob":
            raise ValueError("qualification blob fetch did not supply its object")


def prepare_qualification(repository, commits):
    commits = list(dict.fromkeys(commits))
    if not commits or git(repository, "rev-parse", "HEAD") != commits[0]:
        raise ValueError("qualification must start at its exact source checkout")
    print("qualification inputs: fetching complete commit/tree ancestry", flush=True)
    prepare(repository, commits, full_history=True)
    objects = merge_blob_inputs(repository, commits)
    objects.update(map_blob_inputs(repository, commits[0]))
    materialize_blobs(repository, objects)
    if git(repository, "rev-parse", "HEAD") != commits[0]:
        raise ValueError("qualification preparation changed the source checkout")
    if git(repository, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("qualification history remains shallow")
    print("qualification inputs: exact merge and map objects are available", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", action="append", required=True)
    parser.add_argument("--full-history", action="store_true")
    parser.add_argument(
        "--with-blobs",
        action="store_true",
        help="include file content in comparisons or local merges",
    )
    parser.add_argument(
        "--qualification-inputs",
        action="store_true",
        help="complete ancestry plus only exact merge and implementation-map file inputs",
    )
    parser.add_argument(
        "--scope-inputs",
        action="store_true",
        help="exact head/base trees plus file content only for scope input graphs",
    )
    args = parser.parse_args()
    if args.scope_inputs:
        if args.full_history or args.with_blobs or args.qualification_inputs:
            parser.error("--scope-inputs cannot be combined with other fetch modes")
        prepare_scope(Path.cwd(), args.commit)
        return
    if args.qualification_inputs:
        if not args.full_history or args.with_blobs:
            parser.error(
                "--qualification-inputs requires --full-history without --with-blobs"
            )
        prepare_qualification(Path.cwd(), args.commit)
        return
    prepare(
        Path.cwd(),
        args.commit,
        full_history=args.full_history,
        with_blobs=args.with_blobs,
    )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        # A failed fetch must stop the lane; it must never become an empty diff.
        raise SystemExit(
            f"exact comparison history fetch failed (exit {error.returncode})"
        ) from error
