#!/usr/bin/env python3
"""Prepare only exact Git blobs consumed by the existing CI scope graph."""

import argparse
import json
import os
import subprocess
from pathlib import Path
from pathlib import PurePosixPath
from typing import Iterable

if __package__:
    from . import hepta_ci_dependencies as dependencies
    from . import hepta_ci_history as history
else:
    import hepta_ci_dependencies as dependencies
    import hepta_ci_history as history


class ScopeInputError(RuntimeError):
    """Missing or invalid Git objects must stop scope selection, not widen it."""


def _local_git(root: Path, *arguments: str, input: bytes | None = None) -> bytes:
    environment = os.environ.copy()
    environment["GIT_NO_LAZY_FETCH"] = "1"
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *arguments],
        input=input,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=environment,
    )
    if result.returncode:
        raise ScopeInputError(
            f"exact scope object inspection failed (exit {result.returncode})"
        )
    return result.stdout


def _fetch_blobs(root: Path, object_ids: set[str]) -> None:
    if not object_ids or any(
        not isinstance(value, str) or not dependencies.OID.fullmatch(value)
        for value in object_ids
    ):
        raise ValueError("scope fetch requires exact blob object identities")
    # Missing blobs must be sent even when shallow/promisor commit negotiation
    # would otherwise assume their contents are already available locally.
    result = subprocess.run(
        [
            "git",
            "--no-replace-objects",
            "-C",
            str(root),
            "fetch",
            "--refetch",
            "--filter=blob:none",
            "--no-tags",
            "--no-write-fetch-head",
            "--no-recurse-submodules",
            "--stdin",
            "origin",
        ],
        input="".join(value + "\n" for value in sorted(object_ids)).encode("ascii"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=history.fetch_environment(root),
    )
    if result.returncode:
        # Git's stderr can include transport credentials. Never relay it.
        raise ScopeInputError(
            f"exact scope blob fetch failed (exit {result.returncode})"
        )


class _BlobInputs:
    def __init__(self, root: Path, trees: list[dependencies.ExactTree]):
        self.root = root
        self.revisions = list(dict.fromkeys(tree.revision for tree in trees))
        self.checked: set[str] = set()
        self.required: set[str] = set()
        self.fetches = 0
        self.fetched_blobs = 0
        for tree in trees:
            for path, (kind, object_id) in tree.entries.items():
                if path.endswith(".rs") or PurePosixPath(path).name in {
                    "Cargo.toml",
                    ".gitattributes",
                }:
                    if kind != "blob":
                        raise ScopeInputError("scope source tree entry is not a blob")
                    self.required.add(object_id)
        self.missing = self._missing_objects()

    def _missing_objects(self) -> set[str]:
        missing = set()
        for revision in self.revisions:
            # --missing=print enumerates omissions without triggering lazy fetch.
            # Limit each revision separately; a shared --max-count=1 would omit
            # the other exact snapshot's removed source and dependency edges.
            output = _local_git(
                self.root,
                "rev-list",
                "--objects",
                "--no-object-names",
                "--missing=print",
                "--max-count=1",
                revision,
            )
            for line in output.decode("ascii").splitlines():
                object_id = line.removeprefix("?")
                if not dependencies.OID.fullmatch(object_id):
                    raise ScopeInputError("invalid exact scope object inventory")
                if line.startswith("?"):
                    missing.add(object_id)
        return missing

    def ensure(self, object_ids: set[str]) -> None:
        if any(not dependencies.OID.fullmatch(value) for value in object_ids):
            raise ValueError("scope reads require exact blob object identities")
        pending = object_ids - self.checked
        if not pending:
            return
        absent = pending & self.missing
        if absent:
            _fetch_blobs(self.root, absent)
            self.fetches += 1
            self.fetched_blobs += len(absent)
            self.missing = self._missing_objects()
            if pending & self.missing:
                raise ScopeInputError("scope fetch did not provide the requested blobs")
        ordered = sorted(pending)
        # Only already-present identities reach cat-file. On older Git versions
        # the explicit missing-object inventory also prevents implicit fetching.
        output = _local_git(
            self.root,
            "cat-file",
            "--batch-check=%(objectname) %(objecttype)",
            input="".join(value + "\n" for value in ordered).encode("ascii"),
        )
        if output.splitlines() != [
            (value + " blob").encode("ascii") for value in ordered
        ]:
            raise ScopeInputError("scope object identity or blob type differs")
        self.checked.update(pending)


class ScopeTree(dependencies.ExactTree):
    """Keep ExactTree's byte reader after explicit, authenticated blob admission."""

    def __init__(self, root: Path, revision: str):
        super().__init__(root, revision)
        self.inputs: _BlobInputs | None = None

    def __enter__(self):
        if self.inputs is None:
            self.inputs = _BlobInputs(self.root, [self])
        self.inputs.ensure(self.inputs.required)
        return super().__enter__()

    def read(self, path: str) -> bytes:
        entry = self.entries.get(path)
        if entry is not None:
            if entry[0] != "blob":
                raise ScopeInputError("requested scope source is not a blob")
            # include! and explicit Cargo target paths can have any suffix.
            # Their actual recursive discovery remains in the original _graph.
            self.inputs.ensure({entry[1]})
        return super().read(path)

    def prepare_reads(self, paths: Iterable[str]) -> None:
        """Admit exactly the source blobs discovered by the original graph walk."""
        object_ids = set()
        for path in paths:
            entry = self.entries.get(path)
            if entry is None:
                continue
            if entry[0] != "blob":
                raise ScopeInputError("requested scope source is not a blob")
            object_ids.add(entry[1])
        self.inputs.ensure(object_ids)


def prepare(root: Path, revisions: list[str]) -> dict:
    revisions = list(dict.fromkeys(revisions))
    try:
        history.prepare(root, revisions)
    except subprocess.CalledProcessError as error:
        raise ScopeInputError(
            f"exact scope comparison fetch failed (exit {error.returncode})"
        ) from None
    trees = [ScopeTree(root, revision) for revision in revisions]
    inputs = _BlobInputs(root, trees)
    inputs.ensure(inputs.required)
    bulk_fetches = inputs.fetches
    bulk_fetched_blobs = inputs.fetched_blobs
    summaries = []
    for tree in trees:
        tree.inputs = inputs
        with tree:
            result = dependencies._graph(root, tree.revision, tree)
        summaries.append(
            {
                "revision": tree.revision,
                "owners": len(result.owners),
                "edges": len(result.edges),
                "external_inputs": len(result.external_inputs),
                "opaque_input_consumers": len(result.opaque_input_consumers),
            }
        )
    return {
        "revisions": revisions,
        "required_blob_identities": len(inputs.required),
        "bulk_fetches": bulk_fetches,
        "bulk_fetched_blobs": bulk_fetched_blobs,
        "total_fetches": inputs.fetches,
        "total_fetched_blobs": inputs.fetched_blobs,
        "graphs": summaries,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    root = Path.cwd()
    # Complete both original graph reads while fetch credentials are available.
    # The subsequent unmodified scope command needs no persisted authentication.
    report = prepare(root, [args.head, args.base])
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except ScopeInputError as error:
        raise SystemExit(str(error)) from None
