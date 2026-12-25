#!/usr/bin/env python3
"""Require two fresh native Windows test actions and retain their original reports."""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET

TARGETS = {
    "//codex-rs/git-utils:git-utils-unit-tests": (
        "codex-rs/git-utils/git-utils-unit-tests",
        (
            "git_process::tests::timed_out_git_wrapper_does_not_leave_child_process_running",
            "git_process::tests::timed_out_exited_git_wrapper_does_not_leave_child_process_running",
        ),
    ),
    "//codex-rs/ext/queue:queue-queue_service-test": (
        "codex-rs/ext/queue/queue-queue_service-test",
        ("rejecting_queue_hook_runs_through_its_configured_shell",),
    ),
}
INPUTS = (
    ".bazelrc",
    ".bazelversion",
    "defs.bzl",
    "workspace_root_test_launcher.bat.tpl",
    "MODULE.bazel.lock",
    "codex-rs/Cargo.lock",
    "codex-rs/git-utils/BUILD.bazel",
    "codex-rs/git-utils/src/git_process.rs",
    "codex-rs/git-utils/src/git_process_tests.rs",
    "codex-rs/ext/queue/BUILD.bazel",
    "codex-rs/ext/queue/tests/queue_service.rs",
    "codex-rs/utils/pty/src/win/job.rs",
    ".github/actions/setup-ci/action.yml",
    ".github/actions/setup-bazel-ci/action.yml",
    ".github/actions/prepare-bazel-ci/action.yml",
    ".github/scripts/run-bazel-ci.sh",
    ".github/scripts/run_bazel_with_buildbuddy.py",
    ".github/scripts/collect_windows_process_evidence.py",
    ".github/workflows/windows-bazel-process-native.yml",
)
NAMES = ("test.log", "test.xml")
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def read_stable(path):
    require(path.is_file() and not path.is_symlink(), f"not a regular report: {path}")
    before = path.stat()
    data = path.read_bytes()
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(
        all(getattr(before, key) == getattr(after, key) for key in fields),
        f"report changed while reading: {path}",
    )
    return data, {
        "path": str(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def source_identity(root):
    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(root), *args], text=True
        ).strip()

    require(not git("status", "--porcelain", "--untracked-files=all"), "dirty source")
    return {
        "head": git("rev-parse", "HEAD"),
        "tree": git("rev-parse", "HEAD^{tree}"),
        "inputGitObjects": git("ls-tree", "-r", "HEAD", "--", *INPUTS),
        "inputs": {name: read_stable(root / name)[1] for name in INPUTS},
    }


def candidates(base):
    result = {}
    for label, (relative, _) in TARGETS.items():
        for name in NAMES:
            key = label + "/" + name
            result[key] = sorted(
                base.glob(f"execroot/*/bazel-out/*/testlogs/{relative}/{name}")
            )
    return result


def require_fresh_outputs(base):
    found = {
        key: [str(p) for p in paths] for key, paths in candidates(base).items() if paths
    }
    require(
        not found,
        f"pre-existing test artifacts cannot qualify this invocation: {found}",
    )


def prepare(root, output, base):
    require(os.name == "nt", "this workflow qualifies native Windows only")
    source = source_identity(root)
    require(
        re.fullmatch(r"[0-9a-f]{40}", os.environ["CANDIDATE_SHA"]) is not None
        and source["head"] == os.environ["CANDIDATE_SHA"],
        "checkout does not match the single manual source identity",
    )
    require(base.is_absolute(), "BAZEL_OUTPUT_BASE must be absolute")
    require_fresh_outputs(base)
    raw_bep = output.with_name("bazel-process-events.jsonl")
    require(not raw_bep.exists() and not raw_bep.is_symlink(), "pre-existing BEP path")
    output.mkdir()
    invocation = str(uuid.uuid4())
    with (output / "invocation-id.txt").open("x", encoding="ascii") as stream:
        stream.write(invocation + "\n")
    write_json(
        output / "source.json",
        {
            "source": source,
            "workspace": str(root.resolve()),
            "outputBase": str(base.resolve()),
            "invocation": invocation,
            "runId": os.environ["GITHUB_RUN_ID"],
            "runAttempt": os.environ["GITHUB_RUN_ATTEMPT"],
            "scope": list(TARGETS),
            "testThreads": 2,
            "retries": 0,
            "platform": sys.platform,
            "preExistingTestArtifacts": [],
            "rawBep": str(raw_bep),
        },
    )


def normalized_label(label):
    if label.startswith("@@//"):
        return label[2:]
    if label.startswith("@//"):
        return label[1:]
    return label


def milliseconds(value, modern, legacy):
    if modern in value:
        return (
            datetime.datetime.fromisoformat(
                value[modern].replace("Z", "+00:00")
            ).timestamp()
            * 1000
        )
    require(legacy in value, f"missing execution time: {modern}")
    return int(value[legacy])


def local_uri(uri):
    parsed = urllib.parse.urlsplit(uri)
    require(
        parsed.scheme == "file"
        and parsed.netloc in ("", "localhost")
        and not parsed.query
        and not parsed.fragment,
        f"expected local file URI: {uri}",
    )
    return Path(urllib.request.url2pathname(parsed.path)).resolve(strict=True)


def collect_artifacts(base, output):
    inventory = {}
    artifacts = {}
    for key, found in candidates(base).items():
        inventory[key] = [str(path) for path in found]
        if len(found) != 1:
            continue
        path = found[0]
        require(
            path.resolve().is_relative_to(base.resolve()),
            f"report escapes output base: {path}",
        )
        data, original = read_stable(path)
        label, name = key.rsplit("/", 1)
        destination = output / (label.rsplit(":", 1)[1] + "-" + name)
        with destination.open("xb") as stream:
            stream.write(data)
        artifacts[key] = {"original": original, "copy": read_stable(destination)[1]}
    return inventory, artifacts


def check_reports(label, artifacts):
    log_path = Path(artifacts[label + "/test.log"]["copy"]["path"])
    text = ANSI.sub("", log_path.read_text(encoding="utf-8", errors="replace"))
    rows = re.findall(
        r"^test (\S+) \.\.\. (ok|FAILED|ignored)(?:[^\r\n]*)$", text, re.M
    )
    require(
        rows and len({name for name, _ in rows}) == len(rows),
        f"missing/duplicate libtest identities: {label}",
    )
    outcomes = dict(rows)
    for identity in TARGETS[label][1]:
        require(
            outcomes.get(identity) == "ok",
            f"required original identity did not execute successfully: {identity}",
        )
    require(
        all(status in ("ok", "ignored") for _, status in rows),
        f"failed libtest case: {label}",
    )
    summaries = re.findall(
        r"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; "
        r"(\d+) measured; (\d+) filtered out;",
        text,
        re.M,
    )
    require(len(summaries) == 1, f"expected one full original libtest run: {label}")
    passed, failed, ignored, measured, filtered = map(int, summaries[0])
    require(
        passed == sum(status == "ok" for _, status in rows)
        and passed > 0
        and ignored == sum(status == "ignored" for _, status in rows)
        and failed == measured == filtered == 0,
        f"partial/filtered libtest execution: {label}",
    )
    xml_path = Path(artifacts[label + "/test.xml"]["copy"]["path"])
    xml = ET.parse(xml_path).getroot()
    require(list(xml.iter("testcase")), f"empty XML report: {label}")
    require(
        not any(list(xml.iter(tag)) for tag in ("failure", "error", "skipped"))
        and all(
            int(node.get(key, "0")) == 0
            for node in xml.iter()
            if node.tag in ("testsuite", "testsuites")
            for key in ("failures", "errors", "skipped")
        ),
        f"failed/skipped XML wrapper: {label}",
    )
    return {
        "cases": [{"name": n, "outcome": s} for n, s in rows],
        "passed": passed,
        "ignored": ignored,
    }


def validate_events(events, expected, artifacts):
    started = [event["started"] for event in events if "started" in event]
    finished = [event["finished"] for event in events if "finished" in event]
    require(len(started) == len(finished) == 1, "missing/duplicate invocation boundary")
    require(
        started[0]["uuid"] == expected["invocation"]
        and started[0]["command"] == "test"
        and Path(started[0]["workspaceDirectory"]).resolve()
        == Path(expected["workspace"]).resolve(),
        "BEP does not identify this source checkout and invocation",
    )
    require(
        "exitCode" in finished[0] and int(finished[0]["exitCode"].get("code", 0)) == 0,
        "Bazel invocation did not finish successfully",
    )
    metadata = [
        event["buildMetadata"].get("metadata", {})
        for event in events
        if "buildMetadata" in event
    ]
    require(
        len(metadata) == 1
        and metadata[0].get("COMMIT_SHA") == expected["source"]["head"],
        "BEP source identity does not match checkout",
    )
    results = [event for event in events if "testResult" in event]
    summaries = [event for event in events if "testSummary" in event]
    require(
        len(results) == len(summaries) == len(TARGETS), "both targets must execute once"
    )
    require(
        {normalized_label(event["id"]["testResult"]["label"]) for event in results}
        == set(TARGETS)
        and {
            normalized_label(event["id"]["testSummary"]["label"]) for event in summaries
        }
        == set(TARGETS),
        "missing/unexpected test target",
    )
    build_start = milliseconds(started[0], "startTime", "startTimeMillis")
    observed = []
    for event in results:
        identity, value = event["id"]["testResult"], event["testResult"]
        label = normalized_label(identity["label"])
        require(
            all(int(identity[key]) == 1 for key in ("run", "shard", "attempt")),
            f"retry/run/shard changed: {label}",
        )
        configuration = identity["configuration"]["id"]
        require(bool(configuration), f"missing configuration identity: {label}")
        execution = value.get("executionInfo", {})
        require(
            value.get("status") == "PASSED"
            and not value.get("cachedLocally", False)
            and execution.get("strategy") == "local"
            and not execution.get("cachedRemotely", False)
            and int(execution.get("exitCode", 0)) == 0,
            f"target was not a successful native local execution: {label}",
        )
        require(
            milliseconds(value, "testAttemptStart", "testAttemptStartMillisEpoch")
            >= build_start,
            f"test attempt predates this invocation: {label}",
        )
        summary_event = next(
            item
            for item in summaries
            if normalized_label(item["id"]["testSummary"]["label"]) == label
        )
        summary = summary_event["testSummary"]
        require(
            summary_event["id"]["testSummary"]["configuration"]["id"] == configuration
            and summary.get("overallStatus") == "PASSED"
            and all(
                int(summary.get(key, 0)) == 1
                for key in ("totalRunCount", "runCount", "attemptCount")
            )
            and int(summary.get("totalNumCached", 0)) == 0,
            f"summary is cached/retried/incomplete or has a different configuration: {label}",
        )
        outputs = [
            item
            for item in value.get("testActionOutput", [])
            if item.get("name") in NAMES
        ]
        require(
            len(outputs) == 2 and {item["name"] for item in outputs} == set(NAMES),
            f"missing/duplicate BEP report: {label}",
        )
        for item in outputs:
            original = Path(
                artifacts[label + "/" + item["name"]]["original"]["path"]
            ).resolve()
            require(
                local_uri(item["uri"]) == original,
                f"BEP does not own the retained original report: {label}",
            )
        observed.append(
            {
                "label": label,
                "configuration": configuration,
                "run": 1,
                "shard": 1,
                "attempt": 1,
            }
        )
    return observed


def execution_evidence(events):
    """Retain execution facts without command lines, environment, or auth options."""
    retained = []
    keys = {
        "started": (
            "uuid",
            "command",
            "workspaceDirectory",
            "buildToolVersion",
            "startTime",
            "startTimeMillis",
        ),
        "finished": ("exitCode", "finishTime", "finishTimeMillis"),
        "testResult": (
            "status",
            "cachedLocally",
            "testAttemptStart",
            "testAttemptStartMillisEpoch",
            "testAttemptDuration",
            "testAttemptDurationMillis",
            "testActionOutput",
            "executionInfo",
        ),
        "testSummary": (
            "overallStatus",
            "totalRunCount",
            "runCount",
            "attemptCount",
            "shardCount",
            "totalNumCached",
        ),
    }
    for event in events:
        for kind, fields in keys.items():
            if kind not in event:
                continue
            value = {key: event[kind][key] for key in fields if key in event[kind]}
            if kind == "testResult" and "executionInfo" in value:
                value["executionInfo"] = {
                    key: value["executionInfo"][key]
                    for key in ("strategy", "cachedRemotely", "exitCode")
                    if key in value["executionInfo"]
                }
            if kind == "testResult" and "testActionOutput" in value:
                value["testActionOutput"] = [
                    {key: item[key] for key in ("name", "uri") if key in item}
                    for item in value["testActionOutput"]
                    if item.get("name") in NAMES
                ]
            retained.append({"id": event.get("id", {}), kind: value})
        if "buildMetadata" in event:
            metadata = event["buildMetadata"].get("metadata", {})
            retained.append(
                {
                    "id": event.get("id", {}),
                    "buildMetadata": {
                        "metadata": {"COMMIT_SHA": metadata.get("COMMIT_SHA")}
                    },
                }
            )
    return retained


def verify(root, output, base):
    report = {"passed": False, "nativeTargets": 0}
    try:
        expected = json.loads((output / "source.json").read_text(encoding="utf-8"))
        require(
            expected["source"] == source_identity(root), "source changed while testing"
        )
        require(expected["outputBase"] == str(base.resolve()), "output base changed")
        require(
            expected["preExistingTestArtifacts"] == [], "freshness precondition missing"
        )
        inventory, artifacts = collect_artifacts(base, output)
        report.update(candidates=inventory, artifacts=artifacts)
        raw_bep = output.with_name("bazel-process-events.jsonl")
        require(expected["rawBep"] == str(raw_bep), "BEP path changed")
        data, bep = read_stable(raw_bep)
        events = [json.loads(line) for line in data.splitlines() if line.strip()]
        report["rawBepDigest"] = bep
        write_json(output / "execution-events.json", execution_evidence(events))
        report["executionEvidence"] = read_stable(output / "execution-events.json")[1]
        require(
            len(artifacts) == 4
            and all(len(paths) == 1 for paths in inventory.values()),
            "expected exactly four unambiguous original test.log/test.xml artifacts",
        )
        require(
            (output / "bazel-exit-code.txt").read_text().strip() == "0",
            "original Bazel command failed",
        )
        report["actions"] = validate_events(events, expected, artifacts)
        report["libtest"] = {
            label: check_reports(label, artifacts) for label in TARGETS
        }
        report.update(
            passed=True,
            nativeTargets=2,
            unchangedInputs=True,
            invocation=expected["invocation"],
        )
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        write_json(output / "RESULT.json", report)
    require(report["passed"], report.get("error", "qualification failed"))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "verify"))
    args = parser.parse_args()
    root = Path.cwd()
    output = Path(os.environ["RUNNER_TEMP"]) / "bazel-process-evidence"
    base = Path(os.environ["BAZEL_OUTPUT_BASE"])
    if args.phase == "prepare":
        prepare(root, output, base)
    else:
        result = verify(root, output, base)
        print(
            json.dumps(
                {
                    "passed": result["passed"],
                    "nativeTargets": result["nativeTargets"],
                    "invocation": result["invocation"],
                }
            )
        )


if __name__ == "__main__":
    main()
