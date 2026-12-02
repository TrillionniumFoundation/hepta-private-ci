"""Run both unchanged sample entry points with their installed schema packages.

Only the SDK import is replaced by a local call recorder. This is an offline
sample compatibility observation, not a model invocation or an extra SDK test.
"""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    loader = Path(__file__).with_name("sample_capture_loader.mjs")
    captures = {}
    records = []
    for label, repo in (("baseline", args.baseline), ("candidate", args.candidate)):
        sample = repo / "sdk/typescript/samples/structured_output_zod.ts"
        original_bytes = sample.read_bytes()
        output = args.output / f"actual-sample-{label}-capture.json"
        environment = dict(os.environ)
        environment["CODEX_EXECUTABLE"] = str(args.runtime)
        environment["HEPTA_SCHEMA_CAPTURE_PATH"] = str(output)
        command = [
            "node", "--experimental-strip-types", "--experimental-loader",
            str(loader), str(sample),
        ]
        start = time.monotonic()
        result = subprocess.run(
            command, cwd=repo / "sdk/typescript", env=environment,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        record = {
            "label": label, "argv": command, "cwd": str(repo / "sdk/typescript"),
            "exit_code": result.returncode, "wall_seconds": time.monotonic() - start,
            "sample_sha256": hashlib.sha256(original_bytes).hexdigest(),
            "sample_unchanged": sample.read_bytes() == original_bytes,
        }
        for stream in ("stdout", "stderr"):
            data = getattr(result, stream)
            (args.output / f"actual-sample-{label}-{stream}.log").write_bytes(data)
            record[f"{stream}_sha256"] = hashlib.sha256(data).hexdigest()
        records.append(record)
        (args.output / "actual-sample-command-results.json").write_text(
            json.dumps(records, indent=2) + "\n"
        )
        assert result.returncode == 0, record
        assert record["sample_unchanged"], record
        captures[label] = json.loads(output.read_text())

    dialects = {}
    normalized = copy.deepcopy(captures)
    for label, capture in normalized.items():
        assert capture["realAgentExecution"] is False
        assert [event["method"] for event in capture["events"]] == [
            "constructor", "startThread", "run",
        ]
        schema = capture["events"][-1]["args"][1]["outputSchema"]
        dialects[label] = schema.pop("$schema")
    report = {
        "scope": "Existing structured_output_zod.ts entry point only",
        "real_agent_execution": False,
        "captures_deep_equal": captures["baseline"] == captures["candidate"],
        "schema_dialects": dialects,
        "calls_equal_after_removing_only_schema_dialect": (
            normalized["baseline"] == normalized["candidate"]
        ),
        "sample_source_unchanged_during_capture": all(
            record["sample_unchanged"] for record in records
        ),
        "limitation": "No arbitrary optional, nullable, transform, or provider compatibility claim",
    }
    (args.output / "actual-sample-comparison.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    print(json.dumps(report))
    assert report["calls_equal_after_removing_only_schema_dialect"]
    assert not report["captures_deep_equal"]


if __name__ == "__main__":
    main()
