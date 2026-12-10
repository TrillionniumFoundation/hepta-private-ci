#!/usr/bin/env python3
"""Original full-workspace recipes for the reviewed read-only adapter research."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import time
import xml.etree.ElementTree as ET

PREFIX = "qualification/pft-native24-agentd-ci-20261210"
WORKFLOW = ".github/workflows/pft-native24-agentd.yml"
BASE = "7b19b2269f57776d464d0f5364dd601a2765ba2b"
BRANCH = "research/native24-owner-adapter-20261210-local"
TOOLS = [
    ("just", "https://github.com/casey/just/releases/download/1.58.0/"
     "just-1.58.0-x86_64-unknown-linux-musl.tar.gz",
     "4a5cc2f53e6f0f8c59092a6cc38291eb729d46a7dd95d3ae582008881b84931d"),
    ("cargo-nextest", "https://github.com/nextest-rs/nextest/releases/download/"
     "cargo-nextest-0.9.124/cargo-nextest-0.9.124-x86_64-unknown-linux-gnu.tar.gz",
     "cf3694155011e6e19a7306448b7984e5d0d781417a31478996a9018b7ec78e25"),
]
REQUIRED_TESTS = {
    "native24_unpublished_input_is_bounded_and_missing_authority_never_returns_a_model",
    "native24_research_cold_load_and_real_memory_revocation_destroy_the_resident",
    "native24_research_scope_payload_and_signed_selection_fail_closed",
    "native24_research_bootstrap_rejects_wrong_scope_and_workspace",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def junit_observations(data):
    """Retain retry evidence without changing the repository's retry policy."""
    required = {}
    retries = []
    all_case_names = set()
    for case in ET.fromstring(data).iter():
        if case.tag.rsplit("}", 1)[-1] != "testcase":
            continue
        name = case.attrib.get("name", "")
        all_case_names.add(name)
        short = name.split("::")[-1]
        direct_tags = [child.tag.rsplit("}", 1)[-1] for child in case]
        retry_nodes = []
        for node in case.iter():
            tag = node.tag.rsplit("}", 1)[-1]
            retry_attributes = {}
            for key, value in node.attrib.items():
                if any(token in key.lower() for token in ("retry", "retries", "rerun", "flaky")):
                    if value not in ("0", "false", "False", ""):
                        retry_attributes[key] = value
                elif "attempt" in key.lower():
                    try:
                        if int(value) > 1:
                            retry_attributes[key] = value
                    except ValueError:
                        retry_attributes[key] = value
            if any(token in tag.lower() for token in ("retry", "retries", "rerun", "flaky")) or retry_attributes:
                retry_nodes.append({"tag": tag, "attributes": dict(node.attrib)})
        if retry_nodes:
            retries.append({"name": name, "nodes": retry_nodes})
        if short in REQUIRED_TESTS:
            if short in required:
                raise ValueError("duplicate required testcase in JUnit: " + short)
            required[short] = {"name": name, "children": direct_tags,
                "time": case.attrib.get("time"), "retry_nodes": retry_nodes,
                "passed": not any(tag in direct_tags for tag in ("failure", "error", "skipped"))}
    return required, retries, all_case_names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    checkout = Path(args.checkout).resolve()
    work = Path(args.work_dir).resolve()
    out = Path(args.out).resolve()
    work.mkdir(parents=True, exist_ok=False)
    out.mkdir(parents=True, exist_ok=True)
    logs = out / "commands"
    logs.mkdir(exist_ok=False)
    cargo = checkout / "codex-rs"
    manifest_bytes = (checkout / PREFIX / "CI_INPUTS.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    started = time.monotonic()
    record = {"schema": "hepta.native24-agentd.full-crate-ci.v1", "success": False,
              "prepare_only": args.prepare_only, "commands": [], "base_commit": BASE,
              "input_manifest_sha256": sha(manifest_bytes), "new_scientific_training_jobs": 0,
              "new_inverse_jobs": 0, "production_adoption": False,
              "authorization_scope": "synthetic research Memory and independent research selector only",
              "existing_suite_training_calls": "not instrumented; not a scientific training run",
              "new_native24_accounting": {"exact_native_upper_call_count": None,
                  "known_minimum_native_upper_calls": None,
                  "status": "not yet established; partial or retried numeric attempts are not instrumented"},
              "started_unix_ns": time.time_ns()}
    env = os.environ.copy()
    env.update({"RUSTUP_TOOLCHAIN": "1.96.0", "CARGO_BUILD_JOBS": "2",
                "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0",
                "CARGO_PROFILE_TEST_DEBUG": "0", "CARGO_TERM_COLOR": "never",
                "CARGO_TARGET_DIR": str(work / "target"), "PYTHONDONTWRITEBYTECODE": "1"})
    record["build_environment"] = {key: env[key] for key in (
        "RUSTUP_TOOLCHAIN", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
        "CARGO_PROFILE_DEV_DEBUG", "CARGO_PROFILE_TEST_DEBUG", "CARGO_TERM_COLOR",
        "CARGO_TARGET_DIR")}

    def run(label, argv, cwd=checkout):
        entry = {"label": label, "argv": [str(x) for x in argv], "state": "running"}
        record["commands"].append(entry)
        save(out / "CI_PARTIAL.json", record)
        before = time.monotonic()
        with (logs / (label + ".stdout")).open("wb") as stdout, \
             (logs / (label + ".stderr")).open("wb") as stderr:
            # The Actions step supervises the whole process tree. Do not kill
            # Rust PIDs or interrupt lock waits with an invented per-command gate.
            process = subprocess.run(entry["argv"], cwd=cwd, env=env,
                                     stdout=stdout, stderr=stderr, check=False)
        entry.update(state="finished", exit_code=process.returncode,
                     wall_seconds=time.monotonic() - before)
        for stream in ("stdout", "stderr"):
            data = (logs / (label + "." + stream)).read_bytes()
            entry[stream] = {"bytes": len(data), "sha256": sha(data)}
        save(out / "CI_PARTIAL.json", record)
        if process.returncode:
            raise RuntimeError(f"{label} exited {process.returncode}")
        return (logs / (label + ".stdout")).read_bytes()

    def verify(entries):
        for entry in entries:
            path = Path(entry["path"])
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("source path escapes checkout")
            data = (checkout / path).read_bytes()
            if sha(data) != entry["sha256"] or len(data) != entry["bytes"]:
                raise ValueError("source hash mismatch: " + entry["path"])

    def freeze(label):
        members = []
        for entry in manifest["source_files"]:
            data = (checkout / entry["path"]).read_bytes()
            target = out / label / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            members.append({"path": entry["path"], "bytes": len(data), "sha256": sha(data)})
        result = {"schema": "native24-agentd-source-freeze-v1", "label": label,
                  "base_revision": BASE, "github_sha": env.get("GITHUB_SHA"), "members": members}
        save(out / (label + ".json"), result)
        return result

    try:
        if manifest["base_revision"] != BASE or manifest["branch"] != BRANCH:
            raise ValueError("pinned source context mismatch")
        verify(manifest["source_files"])
        verify(manifest["protected_files"])
        record["input_source_freeze"] = freeze("INPUT_SOURCE")
        if args.prepare_only:
            record.update(success=True, status="input hashes verified; no formatter, compiler or tests")
            return
        if env.get("GITHUB_ACTIONS") != "true" or env.get("GITHUB_EVENT_NAME") != "push":
            raise ValueError("requires the reviewed branch push workflow")
        if env.get("GITHUB_REF") != "refs/heads/" + BRANCH:
            raise ValueError("unexpected branch")
        head = run("git_head", ["git", "rev-parse", "HEAD"]).decode().strip()
        if head != env.get("GITHUB_SHA"):
            raise ValueError("platform commit mismatch")
        run("base_ancestor", ["git", "merge-base", "--is-ancestor", BASE, head])
        changed = set(run("published_paths", ["git", "diff", "--name-only", "--no-renames",
            BASE, head]).decode().splitlines())
        source_paths = {x["path"] for x in manifest["source_files"]}
        if not source_paths <= changed or not all(
            x in source_paths or x == WORKFLOW or x.startswith(PREFIX + "/") for x in changed
        ):
            raise ValueError("unreviewed published path")
        record["published_paths"] = sorted(changed)
        record["github"] = {key: env.get(key) for key in (
            "GITHUB_SHA", "GITHUB_REF", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_REPOSITORY")}
        run("clean_tree", ["git", "diff", "--exit-code"])
        run("clean_index", ["git", "diff", "--cached", "--exit-code"])
        toolbin = work / "tooling"
        toolbin.mkdir()
        env["PATH"] = str(toolbin) + os.pathsep + env["PATH"]
        record["tools"] = []
        for name, url, expected in TOOLS:
            package = work / (name + ".tar.gz")
            run("download_" + name, ["curl", "--fail", "--location", "--connect-timeout", "10",
                "--max-time", "60", "--output", package, url])
            if sha(package.read_bytes()) != expected:
                raise ValueError("tool archive mismatch: " + name)
            with tarfile.open(package, "r:gz") as archive:
                members = [m for m in archive.getmembers() if Path(m.name).name == name and m.isfile()]
                if len(members) != 1 or members[0].size >= 64 * 1024 * 1024:
                    raise ValueError("unexpected tool archive layout")
                data = archive.extractfile(members[0]).read()
            (toolbin / name).write_bytes(data)
            (toolbin / name).chmod(0o755)
            record["tools"].append({"name": name, "url": url,
                "archive_sha256": expected, "binary_sha256": sha(data)})
        run("rustup_install", ["rustup", "toolchain", "install", "1.96.0", "--profile", "minimal",
            "--component", "rustfmt", "--component", "clippy", "--component", "rust-src", "--no-self-update"])
        run("rustc_version", ["rustc", "-Vv"], cargo)
        run("just_version", ["just", "--version"], cargo)
        run("nextest_version", ["cargo", "nextest", "--version"], cargo)
        run("original_just_fmt", ["just", "fmt", "--base", BASE], cargo)
        verify(manifest["protected_files"])
        record["tested_source_freeze"] = freeze("POST_FORMAT_SOURCE")
        format_diff = run("format_diff", ["git", "diff", "--binary", "HEAD", "--"])
        (out / "FORMAT.patch").write_bytes(format_diff)
        formatting_paths = set(run("format_changed_paths", ["git", "diff", "--name-only", "HEAD", "--"]).decode().splitlines())
        if not formatting_paths <= source_paths:
            raise ValueError("formatter changed a file outside the reviewed source set")
        run("workspace_metadata", ["cargo", "metadata", "--no-deps", "--format-version", "1", "--locked"], cargo)
        # Output display does not change selection, retry, timeout or group rules.
        run("original_just_test", ["just", "test", "-p", "codex-hepta-agentd", "--locked",
            "--success-output", "final"], cargo)
        verify(record["tested_source_freeze"]["members"])
        verify(manifest["protected_files"])
        if run("post_test_diff", ["git", "diff", "--binary", "HEAD", "--"]) != format_diff:
            raise ValueError("tests changed tracked source or file modes")
        candidates = [cargo / "target/nextest/local/junit.xml", work / "target/nextest/local/junit.xml"]
        junit_paths = [path for path in candidates if path.is_file()]
        if not junit_paths:
            raise ValueError("successful nextest command has no original JUnit output")
        required = {}
        suite_retry_cases = []
        all_case_names = set()
        seen_junit_hashes = set()
        for index, path in enumerate(junit_paths):
            data = path.read_bytes()
            (out / f"junit-{index}.xml").write_bytes(data)
            if sha(data) in seen_junit_hashes:
                continue
            seen_junit_hashes.add(sha(data))
            observed_required, observed_retries, observed_names = junit_observations(data)
            if set(required) & set(observed_required):
                raise ValueError("different JUnit artifacts repeat a required test")
            required.update(observed_required)
            suite_retry_cases.extend(observed_retries)
            all_case_names.update(observed_names)
        record["required_tests"] = required
        record["suite_retry_cases"] = suite_retry_cases
        if set(required) != REQUIRED_TESTS:
            raise ValueError("missing new native24 integration cases in JUnit")
        if not all(case["passed"] for case in required.values()):
            raise ValueError("new research integration test did not pass")
        test_output = (logs / "original_just_test.stdout").read_text(errors="replace") + \
            (logs / "original_just_test.stderr").read_text(errors="replace")
        marker = "native24 research actor: one typed prediction returned five outputs"
        returns = test_output.count(marker)
        if returns < 1:
            raise ValueError("the passing positive test has no prediction-return log")
        retry_lines = [line for line in test_output.splitlines()
            if re.search(r"\b(?:RETRY|FLAKY|TRY\s+[1-9][0-9]*)\b", line)]
        required_retry_lines = [line for line in retry_lines
            if any(name in line for name in REQUIRED_TESTS)]
        unattributed_retry_lines = [line for line in retry_lines
            if not any(name and name in line for name in all_case_names)]
        required_retried = any(case["retry_nodes"] for case in required.values()) or bool(required_retry_lines)
        exact_count_known = not required_retried and not unattributed_retry_lines and returns == 1
        record["suite_retry_log_lines"] = retry_lines
        record["new_native24_accounting"] = {
            "prediction_return_log_occurrences": returns, "fixed_contexts_per_prediction": 5,
            "required_tests_retried": required_retried,
            "required_retry_log_lines": required_retry_lines,
            "unattributed_retry_log_lines": unattributed_retry_lines,
            "exact_native_upper_call_count": 10 if exact_count_known else None,
            "known_minimum_native_upper_calls": 10,
            "exact_count_condition": "all four new tests passed without retry evidence and exactly one return log",
            "direct_native_counter_instrumentation": False,
            "scope": "fixed-profile calls in the four new tests; complete final positive test proves at least ten",
            "retry_limit": "log output can be repeated; log occurrences are not multiplied into a call count; aborted partial numeric attempts are unknown",
            "duplicate_logged_returns_retained": returns != 1,
            "rejected_paths": "typed Replay, payload and selection errors asserted before numeric entry",
            "new_inverse_jobs": 0, "new_scientific_training_jobs": 0}
        run("original_just_fix", ["just", "fix", "-p", "codex-hepta-agentd", "--locked"], cargo)
        verify(manifest["protected_files"])
        record["post_fix_source_freeze"] = freeze("POST_FIX_SOURCE")
        post_fix_diff = run("post_fix_diff", ["git", "diff", "--binary", "HEAD", "--"])
        (out / "POST_FIX_VS_COMMIT.patch").write_bytes(post_fix_diff)
        post_fix_paths = set(run("post_fix_paths", ["git", "diff", "--name-only", "HEAD", "--"]).decode().splitlines())
        record["post_fix_non_candidate_paths"] = sorted(post_fix_paths - source_paths)
        for name in record["post_fix_non_candidate_paths"]:
            path = checkout / name
            if path.is_file():
                target = out / "ADDITIONAL_POST_FIX_SOURCE" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
        fix_changes = [after["path"] for before, after in zip(
            record["tested_source_freeze"]["members"], record["post_fix_source_freeze"]["members"]
        ) if before["sha256"] != after["sha256"]]
        record["fix_changed_reviewed_sources"] = fix_changes
        record["tests_rerun_after_fix"] = False
        record["success"] = post_fix_diff == format_diff
        record["status"] = "passed" if record["success"] else "fix changed tracked sources or modes; preceding test freeze retained for review"
    except BaseException as error:
        record["error"] = type(error).__name__ + ": " + str(error)
    finally:
        # Even compiler/setup failure retains the actual available source and logs.
        try:
            freeze("FINAL_AVAILABLE_SOURCE")
            for index, path in enumerate((cargo / "target/nextest/local/junit.xml", work / "target/nextest/local/junit.xml")):
                if path.is_file():
                    shutil.copyfile(path, out / f"junit-observed-{index}.xml")
        except BaseException as error:
            record["final_collection_error"] = type(error).__name__ + ": " + str(error)
        record["wall_seconds"] = time.monotonic() - started
        record["finished_unix_ns"] = time.time_ns()
        save(out / "CI_RESULT.json", record)
        print(json.dumps(record, indent=2, sort_keys=True))
    if not record["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
