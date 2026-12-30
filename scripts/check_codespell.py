#!/usr/bin/env python3
"""Run the complete spelling scan and check exact, reviewed occurrences."""

from collections import Counter
from dataclasses import dataclass
import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


SCANNER_VERSION = "2.4.3"
LEDGER = ".github/codespell-reviewed-findings.json"
# Preserve the existing workflow exclusions; this change adds none.
SKIP = (
    "./.git,"
    "./qualification/memory-cell-v6/evidence/v6-evidence.tar.xz.part035,"
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "0fd8928d6215dccda4a789cd4324625b05939e51923d3f8d84c37e705317bf32,"
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "b62a4134a9028ef33b6a06959a4d4aed149806bafcc1f42ffeca699e06398704"
)
FINDING = re.compile(r"(.+):([1-9][0-9]*): (\S+) ==> (.+)")
FALLBACK = re.compile(r'WARNING: Cannot decode file using encoding "utf-8": (.+)')
NEXT_ENCODING = 'WARNING: Trying next encoding "iso-8859-1"'


class GateError(Exception):
    """A scan, identity, or review condition failed."""


@dataclass
class Review:
    ledger_bytes: bytes
    hashes: dict[str, str]
    findings: Counter
    fallbacks: Counter


def fields(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise GateError("Invalid review fields")


def relative_path(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise GateError("Invalid repository path")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or str(path) != value
        or ".." in path.parts
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise GateError("Review paths must be canonical and within the repository")
    return value


def positive_int(value):
    if type(value) is not int or value < 1:
        raise GateError("Review lines and counts must be positive integers")
    return value


def source_hash(root, path):
    file = root / relative_path(path)
    if (
        file.resolve() != file.absolute()
        or not file.resolve().is_relative_to(root)
        or not file.is_file()
    ):
        raise GateError(f"Missing, irregular, or linked review source: {path}")
    return hashlib.sha256(file.read_bytes()).hexdigest()


def load_review(root):
    raw = (root / LEDGER).read_bytes()
    data = json.loads(raw)
    fields(data, {"schema", "codespell_version", "source_tree", "config", "files"})
    if type(data["schema"]) is not int or data["schema"] != 2:
        raise GateError("Unsupported review schema")
    if data["codespell_version"] != SCANNER_VERSION:
        raise GateError("Unsupported review or scanner version")
    if not isinstance(data["source_tree"], str) or not re.fullmatch(
        r"[0-9a-f]{40}", data["source_tree"]
    ):
        raise GateError("Invalid source tree")
    fields(data["config"], {".codespellrc", ".codespellignore"})
    hashes = dict(data["config"])
    findings = Counter()
    fallbacks = Counter()
    if not isinstance(data["files"], list):
        raise GateError("Review files must be a list")
    for file in data["files"]:
        fields(file, {"path", "sha256", "encoding", "reason", "findings"})
        path = relative_path(file["path"])
        if path in hashes:
            raise GateError(f"Duplicate review source: {path}")
        hashes[path] = file["sha256"]
        if not isinstance(file["reason"], str) or not file["reason"].strip():
            raise GateError("Every source review needs a reason")
        if file["encoding"] not in ("utf-8", "iso-8859-1"):
            raise GateError("Unsupported reviewed encoding")
        if file["encoding"] == "iso-8859-1":
            fallbacks[path] += 1
        if not isinstance(file["findings"], list):
            raise GateError("Reviewed findings must be a list")
        if not file["findings"] and file["encoding"] != "iso-8859-1":
            raise GateError(
                "Empty findings require an exact reviewed encoding fallback"
            )
        for item in file["findings"]:
            fields(item, {"line", "token_hex", "count"})
            token_hex = item["token_hex"]
            if not isinstance(token_hex, str) or not re.fullmatch(
                r"(?:[0-9a-f]{2})+", token_hex
            ):
                raise GateError("Review tokens must use canonical byte values")
            token = bytes.fromhex(token_hex).decode("utf-8")
            if not token or any(char.isspace() for char in token):
                raise GateError("Invalid review token")
            key = (path, positive_int(item["line"]), token)
            if key in findings:
                raise GateError("Duplicate occurrence; use its exact count")
            findings[key] = positive_int(item["count"])
    for path, digest in hashes.items():
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise GateError(f"Invalid full source digest: {path}")
    return Review(raw, hashes, findings, fallbacks)


def verify_sources(root, review):
    if (root / LEDGER).read_bytes() != review.ledger_bytes:
        raise GateError("Review ledger changed during the scan")
    for path, digest in review.hashes.items():
        if source_hash(root, path) != digest:
            raise GateError(f"Reviewed source changed: {path}")


def scan_path(value):
    return relative_path(value.replace(os.sep, "/").removeprefix("./"))


def validate_scan(result, review):
    if result.returncode not in (0, 65):
        raise GateError(f"Scanner failed with exit code {result.returncode}")
    observed = Counter()
    for line in result.stdout.splitlines():
        match = FINDING.fullmatch(line)
        if match is None:
            raise GateError("Unexpected scanner output; no diagnostics were waived")
        path, number, token, _ = match.groups()
        observed[(scan_path(path), int(number), token)] += 1
    stderr = result.stderr.splitlines()
    if not stderr or not re.fullmatch(r"0|[1-9][0-9]*", stderr[-1]):
        raise GateError("Missing scanner count or unexpected scanner error")
    count = int(stderr.pop())
    if count != observed.total() or result.returncode != (65 if count else 0):
        raise GateError("Scanner exit, count, and diagnostic stream disagree")
    fallbacks = Counter()
    for start in range(0, len(stderr), 2):
        pair = stderr[start : start + 2]
        match = FALLBACK.fullmatch(pair[0])
        if len(pair) != 2 or match is None or pair[1] != NEXT_ENCODING:
            raise GateError("Unexpected scanner warning or error")
        fallbacks[scan_path(match.group(1))] += 1
    if fallbacks != review.fallbacks:
        raise GateError("Encoding warnings do not match reviewed source identities")
    new = observed - review.findings
    unused = review.findings - observed
    if new or unused:
        raise GateError(
            f"Unreviewed occurrences: {new.total()}; stale occurrences: {unused.total()}"
        )
    return count


def audit(root):
    root = root.resolve()
    if version("codespell") != SCANNER_VERSION:
        raise GateError(f"Install codespell {SCANNER_VERSION} for this scan contract")
    review = load_review(root)
    verify_sources(root, review)
    command = [
        sys.executable,
        "-m",
        "codespell_lib",
        "--count",
        "--disable-colors",
        "--ignore-words",
        ".codespellignore",
        "--skip",
        SKIP,
    ]
    result = subprocess.run(
        command,
        cwd=root,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=1200,
        check=False,
    )
    # Keep the complete raw diagnostics and warnings visible in the job log.
    print(result.stdout, end="")
    print(result.stderr, end="", file=sys.stderr)
    verify_sources(root, review)
    count = validate_scan(result, review)
    print(f"Codespell review: {count} exact occurrences; no unreviewed findings.")
    return 0


def main():
    try:
        return audit(Path(__file__).resolve().parent.parent)
    except (
        GateError,
        OSError,
        PackageNotFoundError,
        ValueError,
        subprocess.SubprocessError,
    ) as error:
        print(f"Codespell review gate failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
