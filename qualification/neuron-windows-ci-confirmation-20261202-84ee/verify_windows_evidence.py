"""Verify the recorded Windows package evidence without rebuilding or networking."""

import gzip
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def main():
    directory = Path(__file__).resolve().parent
    for line in (directory / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        assert hashlib.sha256((directory / name).read_bytes()).hexdigest() == expected, name

    def raw(name):
        path = directory / name
        if not path.exists():
            path = directory / f"{name}.gz"
        data = path.read_bytes()
        return gzip.decompress(data) if path.suffix == ".gz" else data

    def record(name):
        return json.loads(raw(name))

    summary = record("windows-neuron-qualification-summary.json")
    windows_log = raw("windows-neuron-0-test.log")
    matches = re.findall(rb"^test (\S+) \.\.\. ok\s*$", windows_log, re.MULTILINE)
    windows = {case.decode() for case in matches}
    assert len(matches) == len(windows) == 163
    assert summary["windows_cases"] == summary["windows_passed"] == len(windows)
    assert summary["windows_failed"] == summary["windows_ignored"] == 0
    counts = re.findall(
        rb"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;",
        windows_log,
    )
    assert counts == [(b"81", b"0", b"0"), (b"82", b"0", b"0")]

    old_log = raw("pre-fix-windows-job-143243009657.log.gz")
    failures = {
        case.decode() for case in re.findall(rb"test (\S+) \.\.\. FAILED", old_log)
    }
    assert len(failures) == 11 and failures <= windows
    assert failures == {case["case"] for case in summary["pre_fix_failure_coverage"]}

    linux_log = raw("source-fix-original-linux-native-tests.log.gz").decode()
    linux = set(re.findall(
        r"^\s*PASS\s+\[[^\]]+\]\s+\(\s*\d+/166\)\s+codex-hepta-neuron\s+(\S+)\s*$",
        linux_log, re.MULTILINE,
    ))
    assert len(linux) == 166
    assert "166 tests run: 166 passed, 0 skipped" in linux_log
    assert not windows - linux
    assert linux - windows == set(summary["linux_only_cases"])
    source = raw("source-journal-tests-66fc.rs")
    guards = record("windows-platform-exclusion-source.json")
    assert hashlib.sha256(source).hexdigest() == guards["source_sha256"]
    git_blob = hashlib.sha1(b"blob " + str(len(source)).encode() + b"\0" + source).hexdigest()
    assert git_blob == guards["git_blob"]
    assert {case["case"] for case in guards["cases"]} == linux - windows
    observed_guards = []
    for case in guards["cases"]:
        function = case["case"].rsplit("::", 1)[1]
        block = re.search(
            r"(?:#\[[^\n]*\]\s*\n)+fn " + re.escape(function) + r"\(",
            source.decode(),
        ).group(0)
        attributes = re.findall(r"#\[cfg\(([^\n]*)\)\]", block)
        assert attributes == case["cfg"]
        observed_guards.extend(attributes)
    assert sorted(observed_guards) == ['target_os = "linux"', 'target_os = "linux"', "unix"]

    head = record("source-fixture-fix-commit.json")
    merge = record("tested-windows-merge-commit.json")
    assert head["sha"] == summary["source_head"]
    assert merge["sha"] == summary["tested_merge_commit"]
    assert head["commit"]["tree"]["sha"] == merge["commit"]["tree"]["sha"]
    assert head["commit"]["tree"]["sha"] == summary["head_tree"]
    github_log = raw("source-fix-windows-job-143293088545.log.gz").decode()
    assert summary["tested_merge_commit"] in github_log
    assert "hepta-neuron:hepta-neuron-unit-tests" in github_log

    artifacts = record("windows-neuron-target-artifacts.json")
    for artifact in artifacts["artifacts"]:
        data = raw(artifact["artifact"])
        assert len(data) == artifact["bytes"]
        assert hashlib.sha256(data).hexdigest() == artifact["sha256"]
        assert f"/{artifact['sha256']}/{len(data)}" in artifact["uri"]
    target = raw("buildbuddy-neuron-target-response.bin")
    assert hashlib.sha256(target).hexdigest() == artifacts["target_fetch"]["sha256"]
    xml = ET.fromstring(raw("windows-neuron-1-test.xml"))
    assert sum(int(suite.attrib["tests"]) for suite in xml.iter("testsuite")) == 1
    print(json.dumps({
        "windows_unique_passed": len(windows), "linux_unique_passed": len(linux),
        "original_failures_now_passed": len(failures), "platform_exclusions": 3,
        "same_head_and_merge_tree": True, "junit_wrapper_cases": 1,
        "scope": "Recorded #7952 Windows package only; not #7964's independent CI",
    }, indent=2))


if __name__ == "__main__":
    main()
