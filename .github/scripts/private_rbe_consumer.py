#!/usr/bin/env python3
"""Qualify a private ARM image with real remote execution of the original roster."""

import base64
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse
import xml.etree.ElementTree as ET

import buildbuddy_private_registry as private_registry

IMAGE = "ghcr.io/trillionniumfoundation/hepta-rbe-openssh@sha256:3cf2beccba6cc80b1a78bd027736ee58b93e0a793d0385b68a32e38a4185ca7f"
CONFIG = "sha256:3a0f4744121d2e91a4f9eaaab35faf999cebca9788a86ebb417334966600a5cf"
TARGETS = (
    "//codex-rs/hepta-operator-acceptance:hepta-operator-acceptance-tests",
    "//codex-rs/hepta-operator-acceptance:hepta-operator-acceptance-cns-non-test-owner-denial",
)
TRIPLE = "aarch64-unknown-linux-gnu"
MAX_OBJECT = 64 * 1024 * 1024
MAX_DISPATCH_EVENT = 1024 * 1024


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def objects(path):
    """Read concatenated Bazel JSON objects without loading the complete log."""
    decoder = json.JSONDecoder(object_pairs_hook=unique_object)
    buffer = ""
    with path.open(encoding="utf-8") as stream:
        eof = False
        while True:
            buffer = buffer.lstrip()
            if not buffer and eof:
                return
            if buffer:
                try:
                    value, end = decoder.raw_decode(buffer)
                except json.JSONDecodeError:
                    if eof:
                        raise ValueError("incomplete JSON evidence") from None
                else:
                    if len(buffer[:end].encode("utf-8")) > MAX_OBJECT:
                        raise ValueError(
                            "individual execution record exceeds evidence bound"
                        )
                    if not isinstance(value, dict):
                        raise ValueError("execution evidence is not an object")
                    yield value
                    buffer = buffer[end:]
                    continue
            if len(buffer.encode("utf-8")) > MAX_OBJECT:
                raise ValueError("individual execution record exceeds evidence bound")
            chunk = stream.read(262144)
            eof = not chunk
            buffer += chunk


def field(value, snake, camel, default=None):
    if snake in value and camel in value and value[snake] != value[camel]:
        raise ValueError("conflicting protobuf field spellings")
    return value.get(snake, value.get(camel, default))


def label(value):
    # Bazel's canonical label spelling for the main repository.
    if value.startswith("@@//"):
        return value[2:]
    return value


def execution_proof(entries):
    tests = {target: [] for target in TARGETS}
    triples = set()
    rust_actions = []
    for entry in entries:
        target = label(field(entry, "target_label", "targetLabel", ""))
        args = field(entry, "command_args", "commandArgs", [])
        if (
            target in TARGETS
            or target
            == "//codex-rs/hepta-operator-acceptance:hepta-operator-acceptance-lib"
        ):
            if entry.get("mnemonic", "").startswith("Rustc"):
                actual = [
                    arg.split("=", 1)[1] for arg in args if arg.startswith("--target=")
                ]
                actual += [
                    args[index + 1]
                    for index, arg in enumerate(args[:-1])
                    if arg == "--target"
                ]
                triples.update(actual)
                rust_actions.append(
                    {
                        "target": target,
                        "target_triples": actual,
                        "command_args": args,
                        "platform": entry.get("platform"),
                        "action_digest": entry.get("digest"),
                    }
                )
        if target not in tests or entry.get("mnemonic") != "TestRunner":
            continue
        raw_properties = entry.get("platform", {}).get("properties", [])
        properties = unique_object(
            (item["name"], item["value"]) for item in raw_properties
        )
        if (
            entry.get("runner") != "remote"
            or field(entry, "cache_hit", "cacheHit", False) is not False
            or properties.get("container-image") != "docker://" + IMAGE
            or properties.get("Arch") != "arm64"
            or properties.get("OSFamily") != "Linux"
        ):
            raise ValueError(
                "Operator TestRunner did not execute on the exact private ARM platform"
            )
        tests[target].append(
            {
                "runner": entry["runner"],
                "platform": properties,
                "cache_hit": False,
                "exit_code": field(entry, "exit_code", "exitCode", 0),
                "status": entry.get("status", ""),
                "timeout_millis": field(entry, "timeout_millis", "timeoutMillis", 0),
                "action_digest": entry.get("digest"),
                "metrics": entry.get("metrics", {}),
            }
        )
    if triples != {TRIPLE}:
        raise ValueError("actual Operator Rust target triple is missing or differs")
    if any(
        not rows or not any(row["exit_code"] == 0 and not row["status"] for row in rows)
        for rows in tests.values()
    ):
        raise ValueError("a complete successful remote Operator target is missing")
    return {
        "operator_attempts": tests,
        "rust_actions": rust_actions,
        "target_triples": sorted(triples),
    }


def bep_proof(entries, expected_sha, prepared_unix_ms):
    summaries = {}
    finished = []
    started = []
    metadata = []
    for event in entries:
        if "started" in event:
            started.append(event["started"])
        if "buildMetadata" in event:
            metadata.append(event["buildMetadata"].get("metadata", {}))
        if "finished" in event:
            finished.append(event["finished"])
        target = label(event.get("id", {}).get("testSummary", {}).get("label", ""))
        if target in TARGETS and "testSummary" in event:
            if target in summaries:
                raise ValueError("duplicate Operator test summary")
            summaries[target] = event["testSummary"]
    if (
        len(started) != 1
        or started[0].get("command") != "test"
        or started[0].get("buildToolVersion") != "9.0.0"
        or not re.fullmatch(
            "[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", started[0].get("uuid", "")
        )
        or not metadata
        or any(item.get("COMMIT_SHA") != expected_sha for item in metadata)
    ):
        raise ValueError("Bazel invocation identity or source metadata differs")
    start_ms = started[0].get("startTimeMillis")
    if start_ms is None:
        start_ms = int(
            datetime.fromisoformat(
                started[0]["startTime"].replace("Z", "+00:00")
            ).timestamp()
            * 1000
        )
    if int(start_ms) < prepared_unix_ms:
        raise ValueError("Bazel invocation predates the fresh consumer preparation")
    if len(finished) != 1 or finished[0].get("exitCode", {}).get("code", 0) != 0:
        raise ValueError("the full historical test roster did not finish successfully")
    if set(summaries) != set(TARGETS) or any(
        row.get("overallStatus") not in {"PASSED", "FLAKY"}
        for row in summaries.values()
    ):
        raise ValueError("Operator test summaries are incomplete or unsuccessful")
    return {
        "build_started": started[0],
        "build_finished": finished[0],
        "build_metadata": metadata,
        "operator_summaries": summaries,
    }


def junit_proof(raw, expected_ignored=()):
    tree = ET.fromstring(raw)
    rows = [
        {
            "name": item.get("name"),
            "classname": item.get("classname"),
            "skipped": item.find("skipped") is not None,
            "failure": item.find("failure") is not None,
            "error": item.find("error") is not None,
        }
        for item in tree.iter("testcase")
    ]
    counts = {
        "total": len(rows),
        "executed": sum(not row["skipped"] for row in rows),
        "skipped": sum(row["skipped"] for row in rows),
        "failed": sum(row["failure"] or row["error"] for row in rows),
    }
    if not counts["executed"] or counts["failed"]:
        raise ValueError("Operator JUnit has no executed cases or contains failures")
    ignored = {(row["classname"], row["name"]) for row in rows if row["skipped"]}
    if ignored != set(expected_ignored):
        raise ValueError(
            "Operator JUnit ignored identities differ from the reviewed inventory"
        )
    return rows, counts


def audit(output, environment):
    """Fence artifact upload unless the actual retained bytes are credential-free."""
    if output.is_symlink() or not output.is_dir():
        raise ValueError("artifact evidence is not a private directory")
    values = [
        environment[name]
        for name in ("BUILDBUDDY_API_KEY", "HEPTA_RBE_REGISTRY_PASSWORD")
    ]
    if any(not value for value in values):
        raise ValueError("artifact audit requires the current job's credential values")
    patterns = set()
    for value in values:
        raw = value.encode()
        patterns.update(
            (
                raw,
                json.dumps(value)[1:-1].encode(),
                urllib.parse.quote(value, safe="").encode(),
                base64.b64encode(raw),
            )
        )
    patterns.add(
        base64.b64encode(
            (environment["HEPTA_RBE_REGISTRY_USERNAME"] + ":" + values[1]).encode()
        )
    )
    overlap = max(map(len, patterns)) - 1
    records, leaked = [], False
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise ValueError("artifact evidence contains a symbolic link")
        if not path.is_file():
            continue
        relative = str(path.relative_to(output))
        found = any(pattern in relative.encode() for pattern in patterns)
        sha, size, tail = hashlib.sha256(), 0, b""
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1048576), b""):
                sha.update(chunk)
                size += len(chunk)
                combined = tail + chunk
                found = found or any(pattern in combined for pattern in patterns)
                tail = combined[-overlap:] if overlap else b""
        leaked = leaked or found
        records.append(
            {
                "path": relative
                if not found
                else "<credential-bearing evidence withheld>",
                "bytes": size,
                "sha256": sha.hexdigest(),
                "credential_found": found,
            }
        )
    report = {
        "schema": "hepta.private-rbe-artifact-audit.v1",
        "safe_to_upload": not leaked,
        "checked_encodings": [
            "literal",
            "JSON string",
            "URL percent",
            "base64",
            "Docker basic",
        ],
        "files": records,
    }
    (output / "artifact-audit.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
    if leaked:
        raise ValueError("credential material detected; artifact upload is fenced")


def dispatch_source_sha(environment):
    """Read the main dispatch input once from a bounded, stable regular file."""
    try:
        path = Path(environment["GITHUB_EVENT_PATH"])
        if (
            not path.is_absolute()
            or os.name != "posix"
            or not all(
                hasattr(os, name) for name in ("O_NOFOLLOW", "O_NONBLOCK", "O_CLOEXEC")
            )
        ):
            raise ValueError("event descriptor checks unavailable")
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_DISPATCH_EVENT:
            raise ValueError("event is not a bounded regular file")

        def identity(value):
            return (
                value.st_dev,
                value.st_ino,
                value.st_mode,
                value.st_nlink,
                value.st_size,
                value.st_mtime_ns,
                value.st_ctime_ns,
            )

        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
        with os.fdopen(os.open(path, flags), "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode) or identity(before) != identity(opened):
                raise ValueError("event changed before opening")
            raw = stream.read(MAX_DISPATCH_EVENT + 1)
            after = os.fstat(stream.fileno())
        if (
            len(raw) > MAX_DISPATCH_EVENT
            or len(raw) != opened.st_size
            or identity(opened) != identity(after)
            or identity(after) != identity(path.lstat())
        ):
            raise ValueError("event changed while reading")
        event = json.loads(raw, object_pairs_hook=unique_object)
        source_sha = event["inputs"]["source_sha"]
        if not isinstance(source_sha, str) or not re.fullmatch(
            "[0-9a-f]{40}", source_sha
        ):
            raise ValueError("event source SHA is not canonical")
        return source_sha
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        raise ValueError(
            "main dispatch event is not a bounded exact-source request"
        ) from None


def context():
    environment = os.environ
    ref = environment.get("GITHUB_REF")
    event_name = environment.get("GITHUB_EVENT_NAME")
    carrier = ref == "refs/heads/" + private_registry.CARRIER and event_name in {
        "push",
        "workflow_dispatch",
    }
    main_dispatch = ref == "refs/heads/main" and event_name == "workflow_dispatch"
    if (
        environment.get("GITHUB_REPOSITORY") != private_registry.REPOSITORY
        or not (carrier or main_dispatch)
        or environment.get("HEPTA_RBE_PRIVATE_IMAGE") != IMAGE
        or environment.get("HEPTA_RBE_PRIVATE_REGISTRY") != "true"
        or environment.get("CODEX_BAZEL_CI_RUNNER_EXECUTION") != "false"
        or environment.get("RUNNER_ARCH") != "ARM64"
        or platform.system() != "Linux"
        or platform.machine() not in {"aarch64", "arm64"}
    ):
        raise ValueError(
            "private consumer requires the carrier or main dispatch and native ARM context"
        )
    if main_dispatch:
        expected_sha = environment.get("GITHUB_SHA", "")
        if (
            not re.fullmatch("[0-9a-f]{40}", expected_sha)
            or environment.get("GITHUB_WORKFLOW_REF")
            != private_registry.REPOSITORY
            + "/.github/workflows/hepta-rbe-private-consumer.yml@refs/heads/main"
            or dispatch_source_sha(environment) != expected_sha
        ):
            raise ValueError("main dispatch is not bound to the exact workflow commit")
    for name in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        if not re.fullmatch("[1-9][0-9]*", environment.get(name, "")):
            raise ValueError("invalid workflow identity")
    expected = Path(environment["RUNNER_TEMP"]) / (
        "rbe-private-"
        + environment["GITHUB_RUN_ID"]
        + "-"
        + environment["GITHUB_RUN_ATTEMPT"]
    )
    if Path(environment["HEPTA_RBE_EVIDENCE"]) != expected:
        raise ValueError("consumer evidence directory differs")
    return expected


def source_identity():
    environment = {
        key: value
        for key, value in os.environ.items()
        if key in private_registry.PUBLIC_ENVIRONMENT
    }
    environment["GIT_NO_LAZY_FETCH"] = "1"

    def git(*args):
        result = subprocess.run(
            ["git", *args], env=environment, capture_output=True, check=False
        )
        if result.returncode:
            raise ValueError("source identity command failed")
        return result.stdout.decode("utf-8").strip()

    head, tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    if head != os.environ.get("GITHUB_SHA") or git("status", "--porcelain=v1"):
        raise ValueError("source is not the clean workflow commit")
    return {
        "head": head,
        "tree": tree,
        "repository": private_registry.REPOSITORY,
        "ref": os.environ["GITHUB_REF"],
        "run_id": os.environ["GITHUB_RUN_ID"],
        "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
    }


def prepare(output):
    credentials = private_registry.validate(
        ["test", "--config=ci-linux", "--", *TARGETS], os.environ
    )
    output.mkdir(mode=0o700, exist_ok=False)
    result = {
        "status": "failed",
        "image": IMAGE,
        "config_digest": CONFIG,
        "source": source_identity(),
        "commands": [],
        "registry_write_attempted": False,
        "image_build_run": "47935193524",
        "image_source": "59dba827c6cd0a1125d82d66c3556a528c44aba1",
        "historical_image_deadline_unix": 1796684198.2245648,
        "consumer_job_budget_minutes": 120,
    }
    secret_values = [
        credentials["BUILDBUDDY_API_KEY"].encode(),
        credentials["HEPTA_RBE_REGISTRY_PASSWORD"].encode(),
    ]
    secret_values.append(
        base64.b64encode(
            (
                credentials["HEPTA_RBE_REGISTRY_USERNAME"]
                + ":"
                + credentials["HEPTA_RBE_REGISTRY_PASSWORD"]
            ).encode()
        )
    )
    child = {
        key: value
        for key, value in os.environ.items()
        if key in private_registry.PUBLIC_ENVIRONMENT
    }

    def command(name, argv, input_bytes=None):
        started = time.time()
        process = subprocess.run(
            argv, env=child, input=input_bytes, capture_output=True, check=False
        )
        record = {
            "name": name,
            "argv": argv,
            "exit_code": process.returncode,
            "started_unix": started,
            "finished_unix": time.time(),
        }
        leaked = False
        for stream in ("stdout", "stderr"):
            raw = getattr(process, stream)
            contains_credential = any(secret in raw for secret in secret_values)
            record[stream] = {
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "credential_redacted": contains_credential,
            }
            if contains_credential:
                leaked = True
            else:
                (output / (name + "." + stream)).write_bytes(raw)
        result["commands"].append(record)
        if leaked or process.returncode:
            raise ValueError(
                "consumer preflight command failed or emitted credential material"
            )
        return process.stdout

    try:
        with tempfile.TemporaryDirectory(
            prefix="rbe-reader-", dir=os.environ["RUNNER_TEMP"]
        ) as directory:
            os.chmod(directory, 0o700)
            child["DOCKER_CONFIG"] = directory
            command(
                "docker-login",
                [
                    "docker",
                    "login",
                    "ghcr.io",
                    "--username",
                    credentials["HEPTA_RBE_REGISTRY_USERNAME"],
                    "--password-stdin",
                ],
                credentials["HEPTA_RBE_REGISTRY_PASSWORD"].encode(),
            )
            command(
                "docker-pull", ["docker", "pull", "--platform", "linux/arm64", IMAGE]
            )
            images = json.loads(
                command("docker-inspect", ["docker", "image", "inspect", IMAGE])
            )
            if (
                len(images) != 1
                or images[0].get("Id") != CONFIG
                or images[0].get("Architecture") != "arm64"
                or images[0].get("Os") != "linux"
                or IMAGE not in images[0].get("RepoDigests", [])
            ):
                raise ValueError("fresh reader observed a different image")
        result["source_after"] = source_identity()
        if result["source_after"] != result["source"]:
            raise ValueError("source changed during reader preflight")
        result["prepared_unix_ms"] = int(time.time() * 1000)
        result["status"] = "fresh-read-only-token-pull-passed-not-operator-qualified"
    finally:
        (output / "preflight.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n"
        )


def verify(output):
    result = {
        "status": "failed",
        "image": IMAGE,
        "scope": "arm64-only",
        "amd64_qualified": False,
        "original_matrix_gnu_musl_claim": False,
        "full_original_roster": [
            "//...",
            "-//third_party/v8:all",
            "-//codex-rs/v8-poc:v8-poc-unit-tests",
        ],
    }
    try:
        before = json.loads((output / "preflight.json").read_text())
        result["source"] = source_identity()
        if (
            before.get("status")
            != "fresh-read-only-token-pull-passed-not-operator-qualified"
            or result["source"] != before["source"]
        ):
            raise ValueError("fresh reader or source binding failed")
        result["test_step_outcome"] = os.environ.get("HEPTA_RBE_TEST_STEP")
        result.update(
            bep_proof(
                objects(output / "bep.json"),
                before["source"]["head"],
                before["prepared_unix_ms"],
            )
        )
        result.update(execution_proof(objects(output / "execution.json")))
        if result["test_step_outcome"] != "success":
            raise ValueError("original full test command did not succeed")
        cases = {}
        for target in TARGETS:
            package, name = target[2:].split(":")
            path = Path("bazel-testlogs") / package / name / "test.xml"
            raw = path.read_bytes()
            if len(raw) > MAX_OBJECT:
                raise ValueError("Operator JUnit exceeds evidence bound")
            # The reviewed 55-source Operator inventory has no declared ignored cases.
            rows, counts = junit_proof(raw)
            (output / (name + ".xml")).write_bytes(raw)
            retained = []
            base = path.parent.resolve()
            for evidence in sorted(base.rglob("*")):
                if evidence.suffix not in {".xml", ".log"} or not evidence.is_file():
                    continue
                if not evidence.resolve().is_relative_to(base):
                    raise ValueError("Operator test log escapes its output directory")
                relative = evidence.relative_to(base)
                destination = output / name / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                evidence_bytes = evidence.read_bytes()
                destination.write_bytes(evidence_bytes)
                retained.append(
                    {
                        "path": str(relative),
                        "bytes": len(evidence_bytes),
                        "sha256": hashlib.sha256(evidence_bytes).hexdigest(),
                    }
                )
            cases[target] = {
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "cases": rows,
                "counts": counts,
                "retained_attempt_logs": retained,
            }
        result["operator_junit"] = cases
        result["status"] = "arm64-original-roster-and-operator-remote-qualified"
    except Exception as error:
        result["exception"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        (output / "consumer-result.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n"
        )


def main():
    output = context()
    if sys.argv[1:] == ["prepare"]:
        prepare(output)
    elif sys.argv[1:] == ["verify"]:
        verify(output)
    elif sys.argv[1:] == ["audit"]:
        audit(output, os.environ)
    else:
        raise ValueError("expected prepare, verify, or audit")


if __name__ == "__main__":
    main()
