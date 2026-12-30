#!/usr/bin/env python3
"""Run Codespell unchanged and account for exact reviewed historical diagnostics."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys

LEDGER_DIGEST = "500bb143e7631d7350791efc44ad745fe368ff021ae1e86940f9e40c4e6bc681"
SCANNER_VERSION = "2.4.3"
CONFIG_BLOB = "a5ead6554ef995d6561ec33f8c064f4473b72462"
IGNORE_BLOB = "0da447f000de188776a33e770c2d2d77b37f97ee"
SKIP = (
    "./.git,"
    "./qualification/memory-cell-v6/evidence/v6-evidence.tar.xz.part035,"
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "0fd8928d6215dccda4a789cd4324625b05939e51923d3f8d84c37e705317bf32,"
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "b62a4134a9028ef33b6a06959a4d4aed149806bafcc1f42ffeca699e06398704"
)
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
DIAGNOSTIC = re.compile(
    r"(?P<path>.+):(?P<line>[1-9][0-9]*): "
    r"(?P<token>[^\s]+) ==> (?P<suggestion>.+)\Z"
)


def canonical_path(value):
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("invalid repository-relative path")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or ".." in path.parts
        or path.as_posix() != value
        or any(ord(ch) < 32 for ch in value)
    ):
        raise ValueError("noncanonical repository-relative path")
    return value


def diagnostic_digest(token, suggestion):
    payload = json.dumps(
        [token, suggestion], ensure_ascii=True, separators=(",", ":")
    ).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def load_ledger(data, expected_digest):
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("reviewed diagnostic ledger changed")
    ledger = json.loads(data)
    if (
        ledger.get("schema") != 1
        or ledger.get("review_state") != "task-authorized-review"
        or ledger.get("scanner_version") != SCANNER_VERSION
        or ledger.get("config_blob") != CONFIG_BLOB
        or ledger.get("ignore_blob") != IGNORE_BLOB
    ):
        raise ValueError("unreviewed ledger or scanner identity")
    files = {}
    expected = Counter()
    for entry in ledger["entries"]:
        path = canonical_path(entry["path"])
        blob = entry["blob"]
        if path in files or not HEX40.fullmatch(blob):
            raise ValueError("duplicate or invalid ledger file")
        files[path] = blob
        if not entry["diagnostics"]:
            raise ValueError("empty ledger entry")
        for item in entry["diagnostics"]:
            line, digest, count = (
                item["line"],
                item["diagnostic_sha256"],
                item["count"],
            )
            key = (path, line, digest)
            if (
                type(line) is not int
                or line < 1
                or not HEX64.fullmatch(digest)
                or type(count) is not int
                or count < 1
                or key in expected
            ):
                raise ValueError("invalid or duplicate diagnostic record")
            expected[key] = count
    if len(files) != 73 or sum(expected.values()) != 213:
        raise ValueError("reviewed ledger scope must remain 73 files and 213 findings")
    warnings = Counter()
    for entry in ledger["existing_encoding_warnings"]:
        path = canonical_path(entry["path"])
        blob = entry["blob"]
        if (
            path in warnings
            or (path in files and files[path] != blob)
            or not HEX40.fullmatch(blob)
            or entry["from_encoding"] != "utf-8"
            or entry["to_encoding"] != "iso-8859-1"
            or type(entry["count"]) is not int
            or entry["count"] != 1
        ):
            raise ValueError("invalid existing scanner warning")
        files[path] = blob
        warnings[path] = entry["count"]
    if len(warnings) != 16:
        raise ValueError("existing encoding fallback scope changed")
    return files, expected, warnings


def actual_blob(root, path):
    """Bind an exception to both the tracked index and the actual checked-out bytes."""
    canonical_path(path)
    source = root / path
    if source.resolve() != source or not stat.S_ISREG(source.lstat().st_mode):
        raise ValueError(f"not a real regular file: {path}")
    index = subprocess.check_output(
        ["git", "ls-files", "--stage", "-z", "--", path], cwd=root
    )
    records = index.split(b"\0")
    if len(records) != 2 or records[-1]:
        raise ValueError(f"not one tracked stage-zero file: {path}")
    metadata, name = records[0].split(b"\t", 1)
    mode, indexed, stage = metadata.decode("ascii").split()
    if name.decode("utf-8") != path or mode not in {"100644", "100755"} or stage != "0":
        raise ValueError(f"unexpected tracked file identity: {path}")
    worktree = subprocess.check_output(
        ["git", "hash-object", "--no-filters", "--", path], cwd=root, text=True
    ).strip()
    if indexed != worktree or not HEX40.fullmatch(worktree):
        raise ValueError(f"index and worktree bytes differ: {path}")
    return worktree


def verify_files(root, files):
    for path, expected in files.items():
        if actual_blob(root, path) != expected:
            raise ValueError(f"reviewed evidence or scanner config changed: {path}")


def parse_output(stdout, stderr, status, expected_warnings=None):
    """Require the complete original scanner output and its independent count."""
    findings = []
    for line in stdout.splitlines():
        match = DIAGNOSTIC.fullmatch(line)
        if not match:
            raise ValueError("unrecognized scanner output")
        fields = match.groupdict()
        path = canonical_path(fields["path"].removeprefix("./"))
        findings.append(
            (path, int(fields["line"]), fields["token"], fields["suggestion"])
        )
    errors = stderr.splitlines()
    if not errors or not re.fullmatch(r"[0-9]+", errors[-1]):
        raise ValueError("scanner count missing")
    if int(errors[-1]) != len(findings):
        raise ValueError("scanner count disagrees with parsed findings")
    warning_lines = errors[:-1]
    seen_warnings = Counter()
    prefix = 'WARNING: Cannot decode file using encoding "utf-8": '
    fallback = 'WARNING: Trying next encoding "iso-8859-1"'
    if len(warning_lines) % 2:
        raise ValueError("incomplete scanner encoding fallback")
    for first, second in zip(warning_lines[::2], warning_lines[1::2]):
        if not first.startswith(prefix) or second != fallback:
            raise ValueError("unexpected scanner error or warning")
        path = canonical_path(first[len(prefix) :].removeprefix("./"))
        seen_warnings[path] += 1
    if seen_warnings != (expected_warnings or Counter()):
        raise ValueError("new, missing or excessive scanner encoding warning")
    if status != (65 if findings else 0):
        raise ValueError("scanner exited abnormally")
    return findings


def verify_findings(findings, expected):
    actual = Counter(
        (path, line, diagnostic_digest(token, suggestion))
        for path, line, token, suggestion in findings
    )
    if actual != expected:
        raise ValueError(
            f"reviewed diagnostic mismatch: {sum((actual - expected).values())} "
            "unexpected or excess; "
            f"{sum((expected - actual).values())} missing or stale"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        ledger_path = root / "scripts/codespell_evidence_ledger.json"
        files, expected, warnings = load_ledger(ledger_path.read_bytes(), LEDGER_DIGEST)
        ledger_blob = actual_blob(root, "scripts/codespell_evidence_ledger.json")
        if sys.version_info < (3, 11):
            raise ValueError("the scanner requires Python with built-in TOML support")
        scanner = [sys.executable, "-I", "-B", "-m", "codespell_lib"]
        files.update({".codespellrc": CONFIG_BLOB, ".codespellignore": IGNORE_BLOB})
        verify_files(root, files)
        version = subprocess.check_output([*scanner, "--version"], text=True)
        if version.strip() != SCANNER_VERSION:
            raise ValueError("scanner version changed")
        run = subprocess.run(
            [
                *scanner,
                "--count",
                "--ignore-words",
                ".codespellignore",
                "--skip",
                SKIP,
            ],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="strict",
            check=False,
        )
        # Preserve the scanner diagnostics and warnings in the normal job output.
        sys.stdout.write(run.stdout)
        sys.stderr.write(run.stderr)
        findings = parse_output(run.stdout, run.stderr, run.returncode, warnings)
        if actual_blob(root, "scripts/codespell_evidence_ledger.json") != ledger_blob:
            raise ValueError("reviewed ledger changed during scan")
        verify_files(root, files)
        load_ledger(ledger_path.read_bytes(), LEDGER_DIGEST)
        verify_findings(findings, expected)
        print(
            "All 213 reviewed diagnostics match the exact "
            "path, bytes, line, token, suggestion and count ledger. "
            "No additional spelling diagnostic was accepted."
        )
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Codespell evidence check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
