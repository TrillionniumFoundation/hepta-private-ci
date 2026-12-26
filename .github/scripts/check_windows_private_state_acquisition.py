#!/usr/bin/env python3
"""Run the fixed Windows acquisition cases and two production-only reversions."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PRODUCTION = "codex-rs/utils/path-utils/src/private_state_windows_directory.rs"
FIXTURES = ROOT / ".github/fixtures/windows-private-state-acquisition"
PREFIX = "private_state_windows::directory::tests::"
CREATION = PREFIX + "rejects_junction_before_creating_private_leaf"
SUBSTITUTION = PREFIX + "rejects_ancestor_substitution_at_retained_open"
CREATE_NEW = PREFIX + "create_new_rejects_junction_without_creating_redirected_leaf"
SOURCE_SHA256 = "5566974dcbe6ab6de23d12194e97b2dc2b5c220490189ecc67cbc1353b42efa3"
PATCHES = {
    "unchecked-create": "1aaa031306a428ccfe8de916df7c4da31b2fb989df1a225d7ab66d057c146157",
    "path-check-open": "4f43a6263a0478de9d6545d1de943b640e97be4f351234f9872c2880e86cdc2d",
}
COMMAND = [
    "just",
    "test",
    "--locked",
    "-p",
    "codex-utils-path",
    "--lib",
    "-E",
    # Keep the selected mutation universe explicit as the full module grows.
    f"test({CREATION}) | test({SUBSTITUTION}) | test({CREATE_NEW})",
    "--test-threads",
    "1",
    "--no-tests",
    "fail",
    "--retries",
    "0",
    "--success-output",
    "immediate",
    "--failure-output",
    "immediate",
    "--status-level",
    "all",
    "--final-status-level",
    "all",
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def check_result(lane, returncode, output):
    """A compiler error, timeout, wrong failure or incomplete fixture cannot qualify."""
    require(lane in ("positive", *PATCHES), "unrecognized qualification lane")
    clean = re.sub(r"\x1b\[[0-9;]*m", "", output).replace("\r\n", "\n")
    statuses = {}
    progress = {}
    for status, position, total, name in re.findall(
        r"^\s*(PASS|FAIL)\s+\[[^\]\r\n]+\]\s+"
        r"(?:\(([1-9][0-9]*)/([1-9][0-9]*)\)\s+)?codex-utils-path\s+(\S+)\s*$",
        clean,
        re.MULTILINE,
    ):
        require(
            name not in statuses or statuses[name] == status,
            "inconsistent test status",
        )
        statuses[name] = status
        if position:
            require(
                total == "2" and position in {"1", "2"}, "wrong exact test progress"
            )
            require(
                name not in progress or progress[name] == position,
                "inconsistent test progress",
            )
            progress[name] = position
    require(
        not progress or len(progress) == 2 and set(progress.values()) == {"1", "2"},
        "incomplete or duplicate test progress",
    )
    expected = {CREATION: "PASS", SUBSTITUTION: "PASS"}
    if lane == "unchecked-create":
        expected[CREATION] = "FAIL"
    if lane == "path-check-open":
        expected[SUBSTITUTION] = "FAIL"
    require(statuses == expected, f"wrong exact test outcomes: {statuses}")
    require(returncode == (0 if lane == "positive" else 1), "wrong command exit code")
    summaries = re.findall(r"^\s*Summary\s+\[[^\]]+\]\s+(.*)$", clean, re.MULTILINE)
    require(len(summaries) == 1, "missing or duplicate nextest summary")
    counts = (
        "2 tests run: 2 passed"
        if lane == "positive"
        else "2 tests run: 1 passed, 1 failed"
    )
    require(
        re.fullmatch(re.escape(counts) + r", [0-9]+ skipped", summaries[0]),
        "wrong test counts",
    )
    expected_observations = {
        "creation": "denied=true created="
        + ("true" if lane == "unchecked-create" else "false"),
        "substitution": "swapped=true denied=false redirected=true"
        if lane == "path-check-open"
        else "swapped=true denied=true redirected=false",
    }
    observations = re.findall(
        r"^\s*PRIVATE_STATE_ACQUISITION (creation|substitution) (.*)$",
        clean,
        re.MULTILINE,
    )
    require(
        len(observations) == 2 and dict(observations) == expected_observations,
        "missing actual filesystem observations",
    )
    return {"statuses": statuses, "observations": dict(observations)}


# The live qualification uses all three original controls. The two-case
# reader above remains for its retained original output fixtures only.
def check_three_case_result(lane, returncode, output):
    """A compiler error, timeout, wrong failure or incomplete fixture cannot qualify."""
    require(lane in ("positive", *PATCHES), "unrecognized qualification lane")
    clean = re.sub(r"\x1b\[[0-9;]*m", "", output).replace("\r\n", "\n")
    statuses = {}
    progress = {}
    for status, position, total, name in re.findall(
        r"^\s*(PASS|FAIL)\s+\[[^\]\r\n]+\]\s+"
        r"(?:\(([1-9][0-9]*)/([1-9][0-9]*)\)\s+)?codex-utils-path\s+(\S+)\s*$",
        clean,
        re.MULTILINE,
    ):
        require(
            name not in statuses or statuses[name] == status,
            "inconsistent test status",
        )
        statuses[name] = status
        if position:
            require(
                total == "3" and position in {"1", "2", "3"}, "wrong exact test progress"
            )
            require(
                name not in progress or progress[name] == position,
                "inconsistent test progress",
            )
            progress[name] = position
    require(
        not progress or len(progress) == 3 and set(progress.values()) == {"1", "2", "3"},
        "incomplete or duplicate test progress",
    )
    expected = {CREATION: "PASS", SUBSTITUTION: "PASS", CREATE_NEW: "PASS"}
    if lane == "unchecked-create":
        expected[CREATION] = "FAIL"
        expected[CREATE_NEW] = "FAIL"
    if lane == "path-check-open":
        expected[SUBSTITUTION] = "FAIL"
    require(statuses == expected, f"wrong exact test outcomes: {statuses}")
    require(returncode == (0 if lane == "positive" else 1), "wrong command exit code")
    summaries = re.findall(r"^\s*Summary\s+\[[^\]]+\]\s+(.*)$", clean, re.MULTILINE)
    require(len(summaries) == 1, "missing or duplicate nextest summary")
    counts = {
        "positive": "3 tests run: 3 passed",
        "unchecked-create": "3 tests run: 1 passed, 2 failed",
        "path-check-open": "3 tests run: 2 passed, 1 failed",
    }[lane]
    require(
        re.fullmatch(re.escape(counts) + r", [0-9]+ skipped", summaries[0]),
        "wrong test counts",
    )
    expected_observations = {
        "creation": "denied=true created="
        + ("true" if lane == "unchecked-create" else "false"),
        "substitution": "swapped=true denied=false redirected=true"
        if lane == "path-check-open"
        else "swapped=true denied=true redirected=false",
    }
    observations = re.findall(
        r"^\s*PRIVATE_STATE_ACQUISITION (creation|substitution) (.*)$",
        clean,
        re.MULTILINE,
    )
    require(
        len(observations) == 2 and dict(observations) == expected_observations,
        "missing actual filesystem observations",
    )
    return {"statuses": statuses, "observations": dict(observations)}


def git(*arguments):
    return subprocess.check_output(["git", *arguments], cwd=ROOT, text=True).strip()


def main():
    require(sys.platform == "win32", "native Windows is required; no platform skip")
    require(
        len(sys.argv) == 2,
        "usage: check_windows_private_state_acquisition.py EVIDENCE_DIR",
    )
    evidence = Path(sys.argv[1]).resolve()
    require(not evidence.is_relative_to(ROOT), "evidence must be outside the checkout")
    evidence.mkdir(parents=True, exist_ok=False)
    source = ROOT / PRODUCTION
    original = source.read_bytes()
    head, tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    require(
        not git("status", "--porcelain", "--untracked-files=no"),
        "checkout must start clean",
    )
    require(
        sha256(original) == SOURCE_SHA256,
        "production source differs from frozen controls",
    )
    manifest = {
        "source_head": head,
        "source_tree": tree,
        "production_path": PRODUCTION,
        "production_sha256": SOURCE_SHA256,
        "command": COMMAND,
        "lanes": [],
        "rustc": subprocess.check_output(
            ["rustc", "--version", "--verbose"], cwd=ROOT / "codex-rs", text=True
        ),
        "qualified": False,
        "restored": False,
    }
    try:
        for lane in ("positive", *PATCHES):
            record = {"lane": lane}
            manifest["lanes"].append(record)
            try:
                if lane != "positive":
                    patch = FIXTURES / f"{lane}.patch"
                    record["patch_sha256"] = sha256(patch.read_bytes())
                    require(
                        record["patch_sha256"] == PATCHES[lane], "frozen patch changed"
                    )
                    # The full source SHA pins zero-context patch locations;
                    # context-only spaces would fail repository diff checks.
                    subprocess.run(
                        ["git", "apply", "--check", "--unidiff-zero", str(patch)],
                        cwd=ROOT,
                        check=True,
                    )
                    subprocess.run(
                        ["git", "apply", "--unidiff-zero", str(patch)],
                        cwd=ROOT,
                        check=True,
                    )
                    require(
                        git("diff", "--name-only") == PRODUCTION,
                        "negative control must change exactly the acquisition implementation",
                    )
                    (evidence / f"{lane}.patch").write_bytes(patch.read_bytes())
                require(
                    git("diff", "--cached") == "", "negative control changed the index"
                )
                record["production_sha256"] = sha256(source.read_bytes())
                (evidence / f"{lane}.rs").write_bytes(source.read_bytes())
                log = evidence / f"{lane}.log"
                with log.open("wb") as stream:
                    result = subprocess.run(
                        COMMAND,
                        cwd=ROOT / "codex-rs",
                        stdout=stream,
                        stderr=subprocess.STDOUT,
                        check=False,
                        timeout=600,
                    )
                record["exit_code"] = result.returncode
                raw = log.read_bytes()
                record["log_sha256"] = sha256(raw)
                record.update(
                    check_three_case_result(
                        lane, result.returncode, raw.decode("utf-8", "replace")
                    )
                )
                print(json.dumps(record, sort_keys=True), flush=True)
            finally:
                source.write_bytes(original)
                require(git("rev-parse", "HEAD") == head, "source HEAD changed")
                require(
                    not git("status", "--porcelain", "--untracked-files=no"),
                    "qualification failed to restore the original clean source",
                )
        manifest["qualified"] = True
    finally:
        manifest["restored"] = source.read_bytes() == original and not git(
            "status", "--porcelain", "--untracked-files=no"
        )
        (evidence / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
