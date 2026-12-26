#!/usr/bin/env python3
"""Keep a private, complete host diagnostic after the blocking Docker check fails.

The pinned Docker action remains the gate. A host report is separate evidence,
and neither a host success nor a successful upload can replace that result.
"""

import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile
import urllib.parse
import urllib.request


VERSION = "0.19.0"
RUST_VERSION = "1.99.0"
ARCHIVE_SHA256 = "0e8c2aa59128612c90d9e09c02204e912f29a5b8d9a64671b94608cbe09e064f"
ARCHIVE_URL = (
    "https://github.com/EmbarkStudios/cargo-deny/releases/download/0.19.0/"
    "cargo-deny-0.19.0-x86_64-unknown-linux-musl.tar.gz"
)
ARGUMENTS = [
    "--log-level",
    "warn",
    "--manifest-path",
    "./codex-rs/Cargo.toml",
    "--locked",
    "--all-features",
    "check",
    "--hide-inclusion-graph",
    "--config",
    "./codex-rs/deny.toml",
]
INPUTS = ("codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/deny.toml")
LIMITS = {
    "cargo-deny.log": 64 * 1024 * 1024,
    "source-before.json": 4096,
    "source-after.json": 4096,
    "ENVIRONMENT.json": 16384,
    "RESULT.json": 16384,
}
SCOPE = "Host diagnostic only; not the Docker action's original execution or log."


class EvidenceError(Exception):
    pass


def require(condition, code):
    if not condition:
        raise EvidenceError(code)


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2) + "\n")


def source_identity(repository):
    def git(*args):
        return (
            subprocess.check_output(
                ["git", *args], cwd=repository, stdin=subprocess.DEVNULL, timeout=5
            )
            .decode("ascii", "strict")
            .strip()
        )

    return {
        "head": git("rev-parse", "HEAD"),
        "tree": git("rev-parse", "HEAD^{tree}"),
        "clean": not git(
            "status",
            "--porcelain=v1",
            "--untracked-files=normal",
            "--ignore-submodules=none",
        ),
        "inputs_sha256": {name: checksum(repository / name) for name in INPUTS},
    }


def check_source(source):
    require(source.get("clean") is True, "SOURCE_NOT_CLEAN")
    require(
        all(
            re.fullmatch(r"[0-9a-f]{40}", source.get(key, ""))
            for key in ("head", "tree")
        ),
        "INVALID_SOURCE_IDENTITY",
    )
    inputs = source.get("inputs_sha256", {})
    require(
        set(inputs) == set(INPUTS)
        and all(re.fullmatch(r"[0-9a-f]{64}", value) for value in inputs.values()),
        "INVALID_SOURCE_INPUTS",
    )


def check_environment(environment):
    require(
        environment.get("binary_version") == f"cargo-deny {VERSION}"
        and environment.get("release_archive_sha256") == ARCHIVE_SHA256
        and re.fullmatch(r"[0-9a-f]{64}", environment.get("binary_sha256", "")),
        "DIAGNOSTIC_IDENTITY_MISMATCH",
    )
    for name in ("rustc", "cargo"):
        require(
            re.fullmatch(
                re.escape(f"{name} {RUST_VERSION}") + r"(?: \([^\r\n]+\))?",
                environment.get(name, ""),
            ),
            "RUST_VERSION_MISMATCH",
        )


def run_and_record(command, repository, output):
    """Preserve the command's failure even if post-command capture also fails."""
    before = source_identity(repository)
    check_source(before)
    write_json(output / "source-before.json", before)
    log = output / "cargo-deny.log"
    with log.open("xb") as stream:
        completed = subprocess.run(
            command,
            cwd=repository,
            stdin=subprocess.DEVNULL,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=False,
        )
    code = completed.returncode
    exit_code = code if code >= 0 else 128 - code
    capture_error = None
    record = {
        "command": command,
        "returncode": code,
        "exit_code": exit_code,
        "scope": SCOPE,
        "original_blocking_gate_unchanged": True,
    }
    try:
        after = source_identity(repository)
        write_json(output / "source-after.json", after)
        check_source(after)
        require(before == after, "SOURCE_IDENTITY_OR_INPUTS_CHANGED")
        record["log_sha256"] = checksum(log)
    except Exception:
        capture_error = "POST_COMMAND_CAPTURE_FAILED"
    record["capture_error"] = capture_error
    try:
        write_json(output / "RESULT.json", record)
    except Exception:
        capture_error = "RESULT_WRITE_FAILED"
    return exit_code if exit_code else int(capture_error is not None)


def private_directory(path, environment, create):
    temp = Path(environment["RUNNER_TEMP"]).resolve(strict=True)
    root = path.absolute()
    require(
        root.parent.resolve(strict=True) == temp
        and root.name == "cargo-deny-diagnostic"
        and not root.is_symlink(),
        "INVALID_EVIDENCE_DIRECTORY",
    )
    if create:
        root.mkdir(mode=0o700)
    metadata = root.lstat()
    require(
        stat.S_ISDIR(metadata.st_mode)
        and stat.S_IMODE(metadata.st_mode) == 0o700
        and metadata.st_uid == os.geteuid(),
        "NON_PRIVATE_EVIDENCE_DIRECTORY",
    )
    return root


def make_scanner(environment):
    secret_name = re.compile(
        r"token|password|passwd|secret|credential|api.?key|access.?key|auth", re.I
    )
    secrets = {
        value for key, value in environment.items() if value and secret_name.search(key)
    }
    require(all(len(value) >= 8 for value in secrets), "AMBIGUOUS_SHORT_CREDENTIAL")
    needles = set(secrets)
    for value in secrets:
        needles.add(base64.b64encode(value.encode()).decode())
        needles.add(json.dumps(value, ensure_ascii=True)[1:-1])
    syntax = re.compile(
        r"(?i)\b(?:authorization|proxy[-_ ]?authorization|cookie|set[-_ ]?cookie|"
        r"password|passwd|access[-_ ]?token|refresh[-_ ]?token|token|"
        r"api[-_ ]?key|client[-_ ]?secret|secret)\b[\"']?\s*[:=]\s*\S|"
        r"\b(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}|"
        r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----|"
        r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|(?:AKIA|ASIA)[A-Z0-9]{16})\b"
    )
    uri = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s<>\"']+")
    ansi = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")

    def scan(raw):
        try:
            text = raw.decode("utf-8", "strict")
        except UnicodeError:
            raise EvidenceError("NON_UTF8_EVIDENCE") from None
        view = text
        for _ in range(5):
            view = ansi.sub("", view)
            require(
                all(
                    (ord(c) >= 32 and not 127 <= ord(c) <= 159) or c in "\n\r\t"
                    for c in view
                ),
                "UNSUPPORTED_CONTROL_BYTES",
            )
            require(
                not any(value in view for value in needles), "KNOWN_CREDENTIAL_FOUND"
            )
            require(not syntax.search(view), "CREDENTIAL_SYNTAX_FOUND")
            for match in uri.finditer(view):
                try:
                    parsed = urllib.parse.urlsplit(match.group().rstrip(".,);]}"))
                except ValueError:
                    raise EvidenceError("UNPARSEABLE_URI") from None
                require(not parsed.username and not parsed.password, "URI_CREDENTIALS")
                if parsed.query:
                    try:
                        query = urllib.parse.parse_qsl(
                            parsed.query, strict_parsing=True
                        )
                    except ValueError:
                        raise EvidenceError("URI_UNRECOGNIZED_QUERY") from None
                    require(
                        len(query) == 1
                        and query[0][0] in ("branch", "tag", "rev")
                        and re.fullmatch(r"[A-Za-z0-9._/+~^-]{1,256}", query[0][1]),
                        "URI_UNRECOGNIZED_QUERY",
                    )
                if parsed.fragment:
                    cargo_fragment = re.fullmatch(
                        r"(?:[0-9a-fA-F]{40}|(?:[A-Za-z0-9_-]+[@:])?"
                        r"[0-9]+(?:\.[0-9]+){0,2}(?:[-+][A-Za-z0-9.+-]+)?)",
                        parsed.fragment,
                    )
                    docs_anchor = (
                        (
                            parsed.hostname == "embarkstudios.github.io"
                            and parsed.path.startswith("/cargo-deny/")
                        )
                        or (
                            parsed.hostname == "doc.rust-lang.org"
                            and parsed.path.startswith("/cargo/")
                        )
                    ) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", parsed.fragment)
                    require(cargo_fragment or docs_anchor, "URI_UNRECOGNIZED_FRAGMENT")
            if _ == 4:
                break
            try:
                decoded = urllib.parse.unquote(view, encoding="utf-8", errors="strict")
            except UnicodeError:
                raise EvidenceError("UNPARSEABLE_PERCENT_ENCODING") from None
            if decoded == view:
                break
            view = decoded

    return scan


def read_evidence(root, scan):
    files = {}
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for name, limit in LIMITS.items():
            try:
                descriptor = os.open(
                    name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory
                )
                with os.fdopen(descriptor, "rb") as stream:
                    before = os.fstat(stream.fileno())
                    require(
                        stat.S_ISREG(before.st_mode)
                        and before.st_nlink == 1
                        and before.st_uid == os.geteuid(),
                        "NON_REGULAR_EVIDENCE_FILE",
                    )
                    require(before.st_size <= limit, "EVIDENCE_SIZE_LIMIT")
                    raw = stream.read(limit + 1)
                    after = os.fstat(stream.fileno())
                    require(
                        len(raw) == before.st_size == after.st_size
                        and (
                            before.st_dev,
                            before.st_ino,
                            before.st_mtime_ns,
                            before.st_ctime_ns,
                        )
                        == (
                            after.st_dev,
                            after.st_ino,
                            after.st_mtime_ns,
                            after.st_ctime_ns,
                        ),
                        "EVIDENCE_CHANGED_DURING_READ",
                    )
            except OSError:
                raise EvidenceError("MISSING_OR_UNREADABLE_EVIDENCE") from None
            scan(raw)
            files[name] = raw
    finally:
        os.close(directory)
    return files


def collect(output, environment):
    root = private_directory(output, environment, create=False)
    scan = make_scanner(environment)
    files = read_evidence(root, scan)
    before = json.loads(files["source-before.json"])
    after = json.loads(files["source-after.json"])
    check_source(before)
    check_source(after)
    require(before == after, "SOURCE_IDENTITY_OR_INPUTS_CHANGED")
    check_environment(json.loads(files["ENVIRONMENT.json"]))
    record = json.loads(files["RESULT.json"])
    code = record.get("returncode")
    require(type(code) is int and -127 <= code <= 255, "INVALID_EXIT_METADATA")
    require(
        record.get("exit_code") == (code if code >= 0 else 128 - code)
        and record.get("capture_error") is None,
        "INCOMPLETE_COMMAND_EVIDENCE",
    )
    require(
        record.get("command") == [str(root / "cargo-deny"), *ARGUMENTS]
        and record.get("scope") == SCOPE
        and record.get("original_blocking_gate_unchanged") is True,
        "DIAGNOSTIC_COMMAND_MISMATCH",
    )
    require(
        record.get("log_sha256") == hashlib.sha256(files["cargo-deny.log"]).hexdigest(),
        "LOG_IDENTITY_MISMATCH",
    )
    receipt = {
        "schema": "cargo-deny-host-evidence-v1",
        "scope": SCOPE,
        "safe_for_upload": True,
        "source": after,
        "diagnostic_exit_code": record["exit_code"],
        "files": [
            {"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for name, raw in files.items()
        ],
        "privacy_scope": (
            "Known credential values, four percent-decoding layers, authorization syntax "
            "and credential URI forms. No universal detection claim for unknown secrets."
        ),
        "original_payloads_rewritten": False,
    }
    files["evidence-receipt.json"] = (
        json.dumps(receipt, sort_keys=True, indent=2) + "\n"
    ).encode()
    public = root / "public"
    scan(str(public).encode())
    for name, raw in files.items():
        scan(name.encode())
        scan(raw)
    public.mkdir(mode=0o700)
    for name, raw in files.items():
        with (public / name).open("xb") as stream:
            stream.write(raw)
        require((public / name).read_bytes() == raw, "PUBLIC_COPY_MISMATCH")
    require(
        {path.name for path in public.iterdir()} == set(files),
        "PUBLIC_INVENTORY_MISMATCH",
    )
    # The workflow additionally requires this step's success before uploading.
    with open(environment["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        stream.write(f"safe_for_upload=true\npublic_dir={public}\n")
    return receipt


def diagnose(repository, output, environment):
    root = private_directory(output, environment, create=True)
    require(not root.is_relative_to(repository), "EVIDENCE_INSIDE_SOURCE")
    with urllib.request.urlopen(ARCHIVE_URL, timeout=30) as response:
        payload = response.read(32 * 1024 * 1024)
    require(
        hashlib.sha256(payload).hexdigest() == ARCHIVE_SHA256,
        "ARCHIVE_CHECKSUM_MISMATCH",
    )
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        members = [
            member
            for member in archive.getmembers()
            if member.isfile() and member.name.endswith("/cargo-deny")
        ]
        require(len(members) == 1, "INVALID_ARCHIVE_LAYOUT")
        binary = root / "cargo-deny"
        with binary.open("xb") as stream:
            stream.write(archive.extractfile(members[0]).read())
    binary.chmod(0o755)
    observed = {
        "binary_version": subprocess.check_output(
            [str(binary), "--version"], text=True
        ).strip(),
        "binary_sha256": checksum(binary),
        "release_archive_sha256": ARCHIVE_SHA256,
        "rustc": subprocess.check_output(["rustc", "--version"], text=True).strip(),
        "cargo": subprocess.check_output(["cargo", "--version"], text=True).strip(),
    }
    check_environment(observed)
    write_json(root / "ENVIRONMENT.json", observed)
    return run_and_record([str(binary), *ARGUMENTS], repository, root)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--collect-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.collect_only:
            receipt = collect(args.output, os.environ)
            print(
                json.dumps(
                    {
                        "safe_for_upload": True,
                        "diagnostic_exit_code": receipt["diagnostic_exit_code"],
                        "scope": SCOPE,
                    }
                )
            )
            return 0
        return diagnose(args.repository.resolve(strict=True), args.output, os.environ)
    except EvidenceError as error:
        print(json.dumps({"safe_for_upload": False, "error_code": str(error)}))
        return 1
    except Exception:
        # Do not leak an exception containing a URL, path or response into CI logs.
        print(
            json.dumps(
                {"safe_for_upload": False, "error_code": "DIAGNOSTIC_EVIDENCE_FAILED"}
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
