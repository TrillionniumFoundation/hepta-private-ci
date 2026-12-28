#!/usr/bin/env python3
"""Run the pinned spelling tool and accept only reviewed, byte-bound findings."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from pathlib import PurePosixPath
import re
import subprocess
import sys


VERSION = "2.4.3"
MANIFEST = ".github/codespell-reviewed.json"
SCHEMA = "hepta.codespell-reviewed.v1"
MAX_MANIFEST_BYTES = 262144
MAX_REVIEWED_FILE_BYTES = 4194304
MAX_STDOUT_BYTES = 16777216
MAX_STDERR_BYTES = 4194304
SKIP = (
    "./.git,"
    "./qualification/memory-cell-v6/evidence/v6-evidence.tar.xz.part035,"
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "0fd8928d6215dccda4a789cd4324625b05939e51923d3f8d84c37e705317bf32,"
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "b62a4134a9028ef33b6a06959a4d4aed149806bafcc1f42ffeca699e06398704"
)
DIAGNOSTIC = re.compile(r"\./([^:\r\n]+):([1-9][0-9]*): ([^\s]+) ==> (.+)\Z")
ENCODING_PREFIX = 'WARNING: Cannot decode file using encoding "utf-8": ./'
ENCODING_NEXT = 'WARNING: Trying next encoding "iso-8859-1"'


class Rejected(ValueError):
    """The tool result or its reviewed scope could not be established."""


def require(condition, message):
    if not condition:
        raise Rejected(message)


def regular_path(root, relative):
    require(isinstance(relative, str) and relative, "empty repository path")
    path = PurePosixPath(relative)
    require(
        not path.is_absolute()
        and str(path) == relative
        and ".." not in path.parts
        and "\\" not in relative
        and all(ord(char) >= 32 and ord(char) != 127 for char in relative),
        "noncanonical repository path",
    )
    result = root / relative
    require(result.resolve(strict=True) == result, "symlink in reviewed path")
    require(result.is_file(), "reviewed path is not a regular file")
    return result


def read_bounded(path, cap):
    with path.open("rb") as stream:
        content = stream.read(cap + 1)
    require(len(content) <= cap, "input or output exceeds the parser limit")
    return content


def digest(content):
    return hashlib.sha256(content).hexdigest()


def read_manifest(root, relative):
    raw = read_bounded(regular_path(root, relative), MAX_MANIFEST_BYTES)
    document = json.loads(raw)
    require(document["schema"] == SCHEMA, "unknown review schema")
    require(document["tool_version"] == VERSION, "reviewed tool version differs")
    require(
        document["absent_configs"] == ["pyproject.toml", "setup.cfg"],
        "automatic configuration policy differs",
    )
    require(
        set(document["config_pins"]) == {".codespellrc", ".codespellignore"},
        "configuration pin set differs",
    )
    files = document["files"]
    require(isinstance(files, list) and 0 < len(files) <= 1024, "invalid file count")
    expected = Counter()
    pins = dict(document["config_pins"])
    for item in files:
        name = item["path"]
        require(name not in pins and name != relative, "duplicate reviewed path")
        pins[name] = {"bytes": item["bytes"], "sha256": item["sha256"]}
        rows = item["diagnostics"]
        require(isinstance(rows, list) and rows, "empty reviewed diagnostic set")
        for line, word, suggestion, count in rows:
            require(type(line) is int and line > 0, "invalid line")
            require(type(count) is int and 0 < count <= 10000, "invalid count")
            require(
                isinstance(word, str) and re.fullmatch(r"[^\s]+", word),
                "invalid diagnostic word",
            )
            require(
                isinstance(suggestion, str)
                and suggestion
                and "\n" not in suggestion
                and "\r" not in suggestion,
                "invalid diagnostic suggestion",
            )
            key = (name, line, word, suggestion)
            require(key not in expected, "duplicate reviewed diagnostic key")
            expected[key] = count
    require(
        sum(expected.values()) == document["diagnostic_count"],
        "reviewed multiplicity differs",
    )
    warnings = document.get("encoding_warnings", [])
    require(
        isinstance(warnings, list) and len(warnings) <= 1024,
        "invalid encoding warning scope",
    )
    warning_paths = set()
    for warning in warnings:
        require(isinstance(warning, dict), "invalid encoding warning")
        name = warning["path"]
        require(
            isinstance(name, str) and name not in warning_paths and name != relative,
            "duplicate encoding warning path",
        )
        require(
            type(warning["count"]) is int and 0 < warning["count"] <= 10000,
            "invalid encoding warning count",
        )
        warning_paths.add(name)
        pin = {"bytes": warning["bytes"], "sha256": warning["sha256"]}
        require(name not in pins or pins[name] == pin, "encoding warning pin differs")
        pins[name] = pin
    for pin in pins.values():
        require(
            type(pin["bytes"]) is int and 0 <= pin["bytes"] <= MAX_REVIEWED_FILE_BYTES,
            "invalid reviewed byte count",
        )
        require(
            re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]) is not None,
            "invalid reviewed digest",
        )
    return document, pins, expected, digest(raw)


def verify_inputs(root, manifest_path, manifest_digest, document, pins):
    require(
        digest(read_bounded(regular_path(root, manifest_path), MAX_MANIFEST_BYTES))
        == manifest_digest,
        "review manifest changed",
    )
    for relative in document["absent_configs"]:
        require(
            not (root / relative).exists() and not (root / relative).is_symlink(),
            "new automatic configuration requires review",
        )
    for relative, pin in pins.items():
        raw = read_bounded(regular_path(root, relative), MAX_REVIEWED_FILE_BYTES)
        require(
            len(raw) == pin["bytes"] and digest(raw) == pin["sha256"],
            f"reviewed bytes changed: {relative}",
        )


def parse_output(root, stdout, stderr, returncode, expected, expected_warnings=()):
    require(returncode in (0, 65), f"spelling tool failed: exit {returncode}")
    require(
        len(stdout) <= MAX_STDOUT_BYTES and len(stderr) <= MAX_STDERR_BYTES,
        "native output exceeds the parser limit",
    )
    lines = stdout.decode("utf-8", "strict").splitlines()
    observed = Counter()
    for line in lines:
        match = DIAGNOSTIC.fullmatch(line)
        require(match is not None, "unrecognized native diagnostic format")
        name, number, word, suggestion = match.groups()
        regular_path(root, name)
        observed[(name, int(number), word, suggestion)] += 1
    errors = stderr.decode("utf-8", "strict").splitlines()
    require(
        errors and re.fullmatch(r"0|[1-9][0-9]*", errors[-1]),
        "missing or invalid native diagnostic count",
    )
    reported = int(errors.pop())
    encoding_fallbacks = []
    index = 0
    while index < len(errors):
        line = errors[index]
        require(
            line.startswith(ENCODING_PREFIX)
            and index + 1 < len(errors)
            and errors[index + 1] == ENCODING_NEXT,
            "unrecognized native stderr",
        )
        name = line[len(ENCODING_PREFIX) :]
        regular_path(root, name)
        encoding_fallbacks.append(name)
        index += 2
    require(
        Counter(encoding_fallbacks) == Counter(expected_warnings),
        "encoding fallback scope or count differs",
    )
    require(reported == sum(observed.values()), "native count differs from output")
    require(returncode == (65 if reported else 0), "native exit/count disagreement")
    unknown = observed - expected
    missing = expected - observed
    require(not unknown, f"unreviewed findings: {sum(unknown.values())}")
    require(not missing, f"reviewed findings missing: {sum(missing.values())}")
    return {
        "diagnostic_count": reported,
        "reviewed_key_count": len(observed),
        "encoding_fallbacks": encoding_fallbacks,
        "unknown_count": 0,
        "missing_count": 0,
    }


def command(argv, root, audit, name, timeout, record):
    stdout_path = audit / f"{name}.stdout"
    stderr_path = audit / f"{name}.stderr"
    record.update(
        {
            "argv": argv,
            "timeout_seconds": timeout,
            "returncode": None,
            "completed": False,
        }
    )
    with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
        result = subprocess.run(
            argv,
            cwd=root,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            check=False,
            timeout=timeout,
        )
    record.update({"returncode": result.returncode, "completed": True})
    return (
        read_bounded(stdout_path, MAX_STDOUT_BYTES),
        read_bounded(stderr_path, MAX_STDERR_BYTES),
        result.returncode,
    )


def run(root, audit, executable, manifest_path=MANIFEST):
    root = Path(root).resolve(strict=True)
    audit = Path(audit)
    audit_parent = audit.parent.resolve(strict=True)
    require(
        audit_parent != root and root not in audit_parent.parents,
        "audit output must be outside the checked repository",
    )
    audit = audit_parent / audit.name
    audit.mkdir(mode=0o700)
    result = {
        "schema": "hepta.codespell-guard-result.v1",
        "status": "failed",
        "complete": False,
        "native_version": {},
        "native_scan": {},
        "manifest_sha256": None,
        "input_checks": [],
        "output_pins": {},
    }
    try:
        document, pins, expected, manifest_digest = read_manifest(root, manifest_path)
        result["manifest_sha256"] = manifest_digest
        verify_inputs(root, manifest_path, manifest_digest, document, pins)
        result["input_checks"].append("before")
        version, version_error, rc = command(
            [executable, "--version"],
            root,
            audit,
            "version",
            30,
            result["native_version"],
        )
        require(
            rc == 0 and version == (VERSION + "\n").encode() and version_error == b"",
            "pinned tool version not established",
        )
        stdout, stderr, rc = command(
            [
                executable,
                "--disable-colors",
                "--quiet-level=34",
                "--count",
                "--ignore-words",
                ".codespellignore",
                "--skip",
                SKIP,
                ".",
            ],
            root,
            audit,
            "scan",
            900,
            result["native_scan"],
        )
        verify_inputs(root, manifest_path, manifest_digest, document, pins)
        result["input_checks"].append("after")
        warnings = Counter(
            {row["path"]: row["count"] for row in document.get("encoding_warnings", [])}
        )
        result["findings"] = parse_output(root, stdout, stderr, rc, expected, warnings)
        result["status"] = "accepted_reviewed_findings"
        result["complete"] = True
    except (
        Rejected,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        for name in ("version.stdout", "version.stderr", "scan.stdout", "scan.stderr"):
            path = audit / name
            if path.is_file():
                with path.open("rb") as stream:
                    sha = hashlib.file_digest(stream, "sha256").hexdigest()
                result["output_pins"][name] = {
                    "bytes": path.stat().st_size,
                    "sha256": sha,
                }
        with (audit / "result.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=True, indent=2, sort_keys=True)
            stream.write("\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-dir", type=Path, required=True)
    parser.add_argument("--codespell", required=True)
    args = parser.parse_args()
    result = run(Path.cwd(), args.audit_dir, args.codespell)
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
