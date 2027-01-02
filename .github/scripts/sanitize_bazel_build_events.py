#!/usr/bin/env python3
"""Publish Bazel JSON events after redacting known command-metadata secrets."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

MAX_BYTES = 64 * 1024 * 1024
COMMAND_METADATA = ("optionsParsed", "structuredCommandLine", "unstructuredCommandLine")


def sanitize_events(raw: bytes, secret: str) -> tuple[bytes, dict]:
    if not secret or len(raw) > MAX_BYTES:
        raise ValueError("missing redaction credential or oversized input")
    output = []
    events = redactions = changed_events = test_events = 0

    def redact(value):
        nonlocal redactions
        if isinstance(value, str):
            redactions += value.count(secret)
            return value.replace(secret, "[REDACTED]")
        if isinstance(value, list):
            return [redact(item) for item in value]
        if isinstance(value, dict):
            return {key: redact(item) for key, item in value.items()}
        return value

    for line in raw.splitlines(keepends=True):
        if not line.strip():
            output.append(line)
            continue
        event = json.loads(line)
        if not isinstance(event, dict):
            raise ValueError("invalid event")
        before = redactions
        for key in COMMAND_METADATA:
            if key in event:
                event[key] = redact(event[key])
        started = event.get("started")
        if isinstance(started, dict) and "optionsDescription" in started:
            started["optionsDescription"] = redact(started["optionsDescription"])
        encoded = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
        if secret in encoded:
            raise ValueError("credential outside command metadata")
        changed = redactions != before
        output.append((encoded + "\n").encode() if changed else line)
        events += 1
        changed_events += int(changed)
        if any(key in event for key in ("testResult", "testSummary", "finished")):
            if changed:
                raise ValueError("test or terminal event unexpectedly changed")
            test_events += 1
    published = b"".join(output)
    return published, {
        "schema_version": 1,
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "published_sha256": hashlib.sha256(published).hexdigest(),
        "event_count": events,
        "redacted_occurrences": redactions,
        "redacted_command_metadata_events": changed_events,
        "unchanged_test_or_terminal_events": test_events,
        "redaction_scope": [
            "started.optionsDescription",
            *COMMAND_METADATA,
        ],
        "qualification": "Redaction does not establish test invocation membership.",
    }


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.input.resolve() in (args.output.resolve(), args.manifest.resolve()):
            raise ValueError("raw input must remain separate")
        with args.input.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        published, manifest = sanitize_events(
            raw, os.environ.get("BUILDBUDDY_API_KEY", "")
        )
        write_atomic(args.output, published)
        write_atomic(args.manifest, (json.dumps(manifest, indent=2) + "\n").encode())
    except (OSError, ValueError, TypeError, RecursionError):
        print(
            "BEP publication failed; raw command metadata was not published.",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(manifest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
