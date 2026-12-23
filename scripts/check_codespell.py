#!/usr/bin/env python3
"""Check prose and code while preserving byte-bound experimental evidence."""

import argparse
import ast
from collections import defaultdict
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import time

VERSION = "2.4.3"
LEGACY_SKIPS = (
    "./.git",
    "./qualification/memory-cell-v6/evidence/v6-evidence.tar.xz.part035",
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "0fd8928d6215dccda4a789cd4324625b05939e51923d3f8d84c37e705317bf32",
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "b62a4134a9028ef33b6a06959a4d4aed149806bafcc1f42ffeca699e06398704",
)


def relative_path(value):
    path = PurePosixPath(value)
    if (not isinstance(value, str) or path.is_absolute()
            or str(path) != value or any(x in ("", ".", "..") for x in path.parts)
            or "\\" in value or "\n" in value or "," in value):
        raise ValueError("invalid exact spelling-policy path")
    return value


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            value.update(block)
    return value.hexdigest()


def verify_artifact(root, entry):
    name = relative_path(entry["path"])
    path = root / name
    if not path.is_file() or path.is_symlink() or path.resolve() != path.absolute():
        raise ValueError("artifact must be a regular in-tree file: " + name)
    if path.stat().st_size != entry["bytes"] or digest(path) != entry["sha256"]:
        raise ValueError("frozen artifact identity changed: " + name)
    if entry["mode"] not in ("artifact", "encoded_python"):
        raise ValueError("unknown artifact mode")
    return path


def mask_encoded_python(raw):
    """Only remove long base64 literals; adjacent executable text remains checked."""
    text = raw.decode("utf-8")
    tree = ast.parse(text)
    lines = raw.splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))
    spans = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and len(node.value) >= 1024
                and re.fullmatch(r"[A-Za-z0-9+/=_-]+", node.value)):
            start = starts[node.lineno - 1] + node.col_offset
            end = starts[node.end_lineno - 1] + node.end_col_offset
            spans.append((start, end))
    if not spans:
        raise ValueError("encoded source has no qualified base64 literal")
    result = bytearray(raw)
    previous = 0
    for start, end in sorted(spans):
        if start < previous or end <= start:
            raise ValueError("overlapping encoded source spans")
        for index in range(start, end):
            if result[index] not in (10, 13):
                result[index] = 32
        previous = end
    return bytes(result), len(spans)


def read_policies(root):
    artifact_path = root / "scripts/codespell_artifacts.json"
    terms_path = root / "scripts/codespell_terms.json"
    originals = {path: digest(path) for path in (artifact_path, terms_path)}
    artifacts = json.loads(artifact_path.read_text(encoding="utf-8"))
    terms = json.loads(terms_path.read_text(encoding="utf-8"))
    if artifacts["schema"] != 1 or terms["schema"] != 1:
        raise ValueError("unsupported spelling policy schema")
    entries = artifacts["entries"]
    names = [relative_path(entry["path"]) for entry in entries]
    if len(set(names)) != len(names):
        raise ValueError("duplicate artifact path")
    definitions = terms["definitions"]
    if not definitions or any(not explanation.strip() for explanation in definitions.values()):
        raise ValueError("every scoped term needs an explanation")
    scopes = {}
    for name, words in terms["paths"].items():
        relative_path(name)
        if not words or len(set(words)) != len(words):
            raise ValueError("empty or duplicate scoped terms")
        if any(word not in definitions or not re.fullmatch("[a-z]+", word) for word in words):
            raise ValueError("undefined scoped term")
        scopes[name] = tuple(sorted(words))
    return entries, scopes, originals


def tracked_files(root):
    result = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root, capture_output=True, check=True, timeout=30,
    )
    names = sorted(set(os.fsdecode(x) for x in result.stdout.split(b"\0") if x))
    return [name for name in names if (root / name).is_file()]


def legacy_input_names(root, names):
    # Match the pinned upstream directory/file skipping rules, including basenames.
    from codespell_lib._codespell import (
        GlobMatch, flatten_clean_comma_separated_arguments, is_hidden, parse_options,
    )

    previous = Path.cwd()
    try:
        os.chdir(root)
        options, _, _ = parse_options(
            ("--ignore-words", ".codespellignore", "--skip", ",".join(LEGACY_SKIPS))
        )
    finally:
        os.chdir(previous)
    match = GlobMatch(flatten_clean_comma_separated_arguments(options.skip or []))
    selected = []
    for name in names:
        parts = PurePosixPath(name).parts
        components = ["./" + "/".join(parts[:end]) for end in range(1, len(parts) + 1)]
        if any(match.match(x) or is_hidden(x, options.check_hidden) for x in parts):
            continue
        if any(match.match(x) for x in components):
            continue
        selected.append(name)
    words = flatten_clean_comma_separated_arguments(options.ignore_words_list or [])
    return selected, words


def check(root, budget_seconds):
    if importlib.metadata.version("codespell") != VERSION:
        raise ValueError("the reviewed Codespell version is required")
    deadline = time.monotonic() + budget_seconds
    entries, scopes, policy_before = read_policies(root)
    names = tracked_files(root)
    known = set(names)
    if set(scopes) - known:
        raise ValueError("scoped vocabulary names a missing file")
    if {entry["path"] for entry in entries} - known:
        raise ValueError("artifact policy names a missing file")
    verified = {entry["path"]: verify_artifact(root, entry) for entry in entries}
    selected, base_words = legacy_input_names(root, names)
    groups = defaultdict(list)
    excluded = {entry["path"] for entry in entries if entry["mode"] == "artifact"}
    encoded = {entry["path"] for entry in entries if entry["mode"] == "encoded_python"}
    failed = False
    batches = 0
    masked_literals = 0
    with tempfile.TemporaryDirectory(prefix="hepta-spelling-") as directory:
        temporary = Path(directory)
        replacements = {}
        for name in selected:
            if name in excluded:
                continue
            target = "./" + name
            if name in encoded:
                masked, count = mask_encoded_python(verified[name].read_bytes())
                masked_literals += count
                path = temporary / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(masked)
                replacements[str(path)] = target
                target = str(path)
            groups[scopes.get(name, ())].append(target)
        for words, paths in sorted(groups.items()):
            for offset in range(0, len(paths), 128):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("spelling scan exceeded its wall budget")
                argv = [
                    sys.executable, "-I", "-m", "codespell_lib", "--count",
                    "--ignore-words", ".codespellignore",
                    "--ignore-words-list", ",".join(sorted(set(base_words) | set(words))),
                    "--skip", ",".join(LEGACY_SKIPS), "--", *paths[offset:offset + 128],
                ]
                result = subprocess.run(
                    argv, cwd=root, capture_output=True, timeout=min(300, remaining),
                )
                for data, stream in ((result.stdout, sys.stdout), (result.stderr, sys.stderr)):
                    output = data.decode("utf-8", errors="replace")
                    for temporary_name, original_name in replacements.items():
                        output = output.replace(temporary_name, original_name)
                    stream.write(output)
                batches += 1
                if result.returncode not in (0, 65):
                    raise RuntimeError("Codespell failed with status " + str(result.returncode))
                failed |= result.returncode != 0
    for entry in entries:
        verify_artifact(root, entry)
    if any(digest(path) != before for path, before in policy_before.items()):
        raise ValueError("spelling policy changed during the scan")
    summary = {
        "files_discovered": len(names), "legacy_skipped": len(names) - len(selected),
        "files_submitted": len(set(selected) - excluded),
        "byte_bound_artifacts": len(excluded), "encoded_sources": len(encoded),
        "masked_literals": masked_literals, "scoped_vocabulary_files": len(scopes),
        "scanner_batches": batches, "codespell_version": VERSION, "passed": not failed,
    }
    print("Spelling input accounting: " + json.dumps(summary, sort_keys=True))
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--timeout-seconds", type=int, default=1200)
    args = parser.parse_args()
    if not 1 <= args.timeout_seconds <= 1500:
        parser.error("wall budget must be between 1 and 1500 seconds")
    try:
        return check(args.root.resolve(), args.timeout_seconds)
    except Exception as error:
        print("Spelling input failure: " + type(error).__name__ + ": " + str(error),
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
