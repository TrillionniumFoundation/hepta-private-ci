#!/usr/bin/env python3
"""Run the ordinary spelling scan with reviewed, immutable source locations."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys


VERSION = "2.4.3"
SCHEMA = "hepta.codespell.reviewed-locations.v1"
FINDING = re.compile(r"(.+?):([1-9][0-9]*): (.+?) ==> (.*)")
ENCODING_WARNING = re.compile(
    r'WARNING: Cannot decode file using encoding "utf-8": (.+)'
)
NEXT_ENCODING = 'WARNING: Trying next encoding "iso-8859-1"'


def relative_path(value):
    if value.startswith("./"):
        value = value[2:]
    path = PurePosixPath(value)
    if (
        not value
        or path.is_absolute()
        or ".." in path.parts
        or path.as_posix() != value
        or any(ord(char) < 32 for char in value)
    ):
        raise ValueError("invalid repository path")
    return value


def source_bytes(root, name, expected_size):
    path = root
    for part in PurePosixPath(relative_path(name)).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("source path contains a symbolic link: " + name)
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_size != expected_size
        ):
            raise ValueError("source file identity differs: " + name)
        data = stream.read(expected_size + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(before, key) != getattr(after, key) for key in fields):
        raise ValueError("source file changed during read: " + name)
    if len(data) != expected_size:
        raise ValueError("source file length changed during read: " + name)
    return data


def git_blob(data):
    return hashlib.sha1(
        b"blob " + str(len(data)).encode("ascii") + b"\0" + data
    ).hexdigest()


def decoded_text(points):
    if not isinstance(points, list) or not points:
        raise ValueError("empty reviewed text")
    if any(
        type(value) is not int
        or value < 32
        or value > 0x10FFFF
        or 0xD800 <= value <= 0xDFFF
        for value in points
    ):
        raise ValueError("invalid reviewed text")
    return "".join(chr(value) for value in points)


def unique_json_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def load_reviews(root, manifest):
    document = json.loads(
        manifest.read_text(encoding="utf-8"), object_pairs_hook=unique_json_pairs
    )
    if document.get("schema") != SCHEMA or document.get("checker_version") != VERSION:
        raise ValueError("reviewed source contract version differs")
    if not re.fullmatch("[0-9a-f]{40}", document.get("reviewed_source_commit", "")):
        raise ValueError("reviewed source commit missing")
    expected = Counter()
    pins = {}
    files = document.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("reviewed source files missing")
    for item in files:
        name = relative_path(item["path"])
        size = item["bytes"]
        sha = item["git_blob_sha1"]
        if (
            name in pins
            or type(size) is not int
            or not 0 < size <= 16 * 1024 * 1024
            or not re.fullmatch("[0-9a-f]{40}", sha)
            or not isinstance(item.get("reason"), str)
            or not item["reason"].strip()
        ):
            raise ValueError("invalid or duplicate reviewed source")
        data = source_bytes(root, name, size)
        if git_blob(data) != sha:
            raise ValueError("reviewed source bytes changed: " + name)
        pins[name] = (size, sha)
        entries = item.get("findings")
        if not isinstance(entries, list) or not entries:
            raise ValueError("empty reviewed findings")
        for entry in entries:
            line, count = entry["line"], entry["count"]
            if type(line) is not int or line < 1 or type(count) is not int or count < 1:
                raise ValueError("invalid reviewed finding position or count")
            key = (
                name,
                line,
                decoded_text(entry["word_codepoints"]),
                decoded_text(entry["suggestion_codepoints"]),
            )
            if key in expected:
                raise ValueError("duplicate reviewed finding")
            expected[key] = count
    return expected, pins


def parse_output(stdout, stderr):
    findings = Counter()
    diagnostics = []
    for raw in (stdout, stderr):
        lines = raw.decode("utf-8", errors="strict").splitlines()
        index = 0
        while index < len(lines):
            line = lines[index]
            index += 1
            if not line:
                continue
            match = FINDING.fullmatch(line)
            if match:
                name, number, word, suggestion = match.groups()
                findings[(relative_path(name), int(number), word, suggestion)] += 1
                continue
            warning = ENCODING_WARNING.fullmatch(line)
            if warning and index < len(lines) and lines[index] == NEXT_ENCODING:
                relative_path(warning.group(1))
                diagnostics.extend((line, lines[index]))
                index += 1
                continue
            raise ValueError("unrecognized checker output: " + line[:500])
    return findings, diagnostics


def assess(returncode, stdout, stderr, expected):
    if returncode not in (0, 65):
        raise ValueError("checker failed with exit " + str(returncode))
    found, diagnostics = parse_output(stdout, stderr)
    if (returncode == 0) != (not found):
        raise ValueError("checker exit and findings disagree")
    unexpected = found - expected
    missing = expected - found
    return {
        "accepted": not unexpected and not missing,
        "raw_checker_exit": returncode,
        "raw_findings": sum(found.values()),
        "reviewed_findings": sum((found & expected).values()),
        "unexpected": [list(key) + [count] for key, count in unexpected.items()],
        "missing": [list(key) + [count] for key, count in missing.items()],
        "encoding_diagnostics": diagnostics,
    }


def write_bytes(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def execute(root, manifest, logs, timeout):
    root = root.resolve(strict=True)
    logs = logs.resolve()
    if logs == root or root in logs.parents:
        raise ValueError("checker logs must be outside the repository")
    logs.mkdir(parents=True, exist_ok=False)
    result = {"schema": "hepta.codespell.review-result.v1", "accepted": False}
    try:
        expected, pins = load_reviews(root, manifest)
        version = subprocess.run(
            [sys.executable, "-I", "-m", "codespell_lib", "--version"],
            cwd=root,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=30,
        )
        write_bytes(logs / "version.stdout", version.stdout)
        write_bytes(logs / "version.stderr", version.stderr)
        if (
            version.returncode != 0
            or version.stdout.strip() != VERSION.encode("ascii")
            or version.stderr
        ):
            raise ValueError("checker version verification failed")
        # No CLI skip override: the checked-in configuration owns the scan scope.
        command = [
            sys.executable,
            "-I",
            "-m",
            "codespell_lib",
            "--ignore-words",
            ".codespellignore",
        ]
        completed = subprocess.run(
            command,
            cwd=root,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
        )
        write_bytes(logs / "checker.stdout", completed.stdout)
        write_bytes(logs / "checker.stderr", completed.stderr)
        result.update(
            command=command,
            checker_version=VERSION,
            reviewed_files=len(pins),
            raw_checker_exit=completed.returncode,
        )
        result.update(
            assess(completed.returncode, completed.stdout, completed.stderr, expected)
        )
        for name, (size, sha) in pins.items():
            if git_blob(source_bytes(root, name, size)) != sha:
                raise ValueError("reviewed source changed during scan: " + name)
        if not result["accepted"]:
            sys.stdout.buffer.write(completed.stdout)
            sys.stderr.buffer.write(completed.stderr)
        return 0 if result["accepted"] else 65
    except subprocess.TimeoutExpired as error:
        result["accepted"] = False
        result["error"] = "checker timeout"
        result["timeout_seconds"] = error.timeout
        write_bytes(logs / "timeout.stdout", error.stdout or b"")
        write_bytes(logs / "timeout.stderr", error.stderr or b"")
        return 124
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        result["accepted"] = False
        result["error"] = str(error)
        print("Spelling check rejected: " + str(error), file=sys.stderr)
        return 2
    finally:
        write_bytes(
            logs / "result.json",
            (json.dumps(result, ensure_ascii=True, indent=2) + "\n").encode("utf-8"),
        )
        print(
            "Spelling check: "
            + json.dumps(
                {
                    key: value
                    for key, value in result.items()
                    if key not in ("unexpected", "missing", "encoding_diagnostics")
                },
                sort_keys=True,
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--log-dir", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=1500)
    args = parser.parse_args()
    if args.timeout < 1 or args.timeout > 1500:
        parser.error("timeout must be between 1 and 1500 seconds")
    manifest = args.manifest or args.repo / ".codespell-reviewed.json"
    return execute(args.repo, manifest, args.log_dir, args.timeout)


if __name__ == "__main__":
    sys.exit(main())
