"""Run one owned ACL counterfactual after the unchanged Windows unit target.

This script never converts the preceding target's failure into success. A valid
counterfactual is a physical replacement mutation followed by one exact failing
assertion, with the positive source restored in finally. It is not B11 closure.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET


TARGET = "//codex-rs/windows-sandbox-rs:windows-sandbox-rs-unit-tests"
CASE = "acl::tests::identity_repair_tests::deny_repair_rejects_a_replaced_path_before_mutating_either_object"
SOURCE = "codex-rs/windows-sandbox-rs/src/acl_deny.rs"
TEST_SOURCE = "codex-rs/windows-sandbox-rs/src/acl_identity_repair_tests.rs"
POSITIVE = "53c40afe14a6344babf55789bfa8a3f64f5f8d7c"
NEGATIVE = "6b3043f8e8dc0076f9fa900dc98dafc4375ab766"
TEST_BLOB = "a19c16a9dced907e14afa8a8c470fbe9482d8991"
CHECK = b"""    if file_identity(&writable, path)? != expected {
        return Err(anyhow!("ACL repair target changed for {}", path.display()));
    }"""
IGNORED_CHECK = b"    let _ = file_identity(&writable, path)? != expected;"
MARKER = "deny_repair_identity: directory=false returned_ok=true replacement_changed=true original_changed=false"
ASSERTION = "a replacement object must not receive the queried object's deny"
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(body):
    return {
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(body)).encode() + b"\0" + body
        ).hexdigest(),
    }


def git_bash_record(path):
    require(os.name == "nt", "the explicit Git Bash executable requires native Windows")
    require(
        path.is_absolute() and path.name.casefold() == "bash.exe",
        "Git Bash must be an explicit absolute Windows bash.exe path",
    )
    require(
        path.is_file(), "the workflow's explicit Git Bash executable does not exist"
    )
    return {"path": str(path), **digest(path.read_bytes())}


def bazel_environment(archive):
    # Native Python uppercases environment keys. Git Bash needs the original
    # MSVC spellings used by run-bazel-ci.sh; keep the actual inherited values.
    env = os.environ.copy()
    for name in (
        "UCRTVersion",
        "UniversalCRTSdkDir",
        "VCToolsInstallDir",
        "WindowsLibPath",
        "WindowsSdkBinPath",
        "WindowsSdkDir",
        "WindowsSDKLibVersion",
        "WindowsSDKVersion",
    ):
        aliases = [key for key in env if key.casefold() == name.casefold()]
        values = {env[key] for key in aliases}
        require(
            len(values) <= 1,
            f"conflicting inherited Windows toolchain environment: {name}",
        )
        if name in ("UniversalCRTSdkDir", "VCToolsInstallDir", "WindowsSdkDir"):
            require(
                len(values) == 1 and next(iter(values)),
                f"missing required inherited Windows toolchain environment: {name}",
            )
        if aliases:
            value = env[aliases[0]]
            for key in aliases:
                del env[key]
            env[name] = value
    env["CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR"] = str(archive)
    return env


def save(directory, name, value):
    (directory / name).write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def replace_owned_source(path, body):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix="b11-identity-", suffix=".tmp", dir=path.parent, delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(body)
            output.flush()
            os.fsync(output.fileno())
        os.chmod(temporary, path.stat().st_mode)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def git(root, *args):
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, check=False)
    require(
        result.returncode == 0,
        f"read-only git command failed: {args!r}: {result.stderr!r}",
    )
    return result.stdout


def canonical(body, expected, description):
    normalized = body.replace(b"\r\n", b"\n")
    require(
        b"\r" not in normalized, f"unexpected newline representation: {description}"
    )
    require(
        body == normalized or body == normalized.replace(b"\n", b"\r\n"),
        f"mixed newline representation: {description}",
    )
    require(
        digest(normalized)["git_blob"] == expected,
        f"source blob mismatch: {description}",
    )
    return normalized


def source_guard(root, head, expected, dirty):
    require(git(root, "rev-parse", "HEAD").decode().strip() == head, "HEAD changed")
    require(
        not git(root, "diff", "--cached", "--name-only"),
        "ordinary index has staged changes",
    )
    status = (
        git(root, "status", "--porcelain=v1", "--untracked-files=all")
        .decode()
        .splitlines()
    )
    require(
        status == ([f" M {SOURCE}"] if dirty else []),
        f"unexpected worktree status: {status!r}",
    )
    canonical((root / SOURCE).read_bytes(), expected, SOURCE)
    canonical((root / TEST_SOURCE).read_bytes(), TEST_BLOB, TEST_SOURCE)
    return {
        "head": head,
        "head_tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
        "source": digest((root / SOURCE).read_bytes()),
        "source_canonical_git_blob": expected,
        "tests": digest((root / TEST_SOURCE).read_bytes()),
        "status": status,
        "index_entries": digest(git(root, "ls-files", "--stage")),
        "locks": {
            name: digest((root / name).read_bytes())
            for name in ("codex-rs/Cargo.lock", "MODULE.bazel.lock")
        },
    }


def retained_log(root, head, tree, dirty):
    """Use only exact-target copies from this step's wrapper-owned archive."""
    records = []
    for kind in ("failed-test-logs", "selected-target-test-logs"):
        for path in (root / kind).glob("invocation-*/manifest.json"):
            require(not path.is_symlink(), "collector manifest is a symlink")
            manifest = json.loads(path.read_text(encoding="utf-8"))
            if TARGET not in manifest.get("selected_targets", []):
                continue
            require(
                manifest.get("complete_for_selected_targets") is True
                and not manifest.get("errors"),
                "collector target copy is incomplete",
            )
            source = manifest.get("source", {})
            require(
                source
                == {"commit": head, "tree": tree, "tracked_worktree_dirty": dirty},
                "collector source does not match this exact phase",
            )
            selected = {}
            for row in manifest.get("files", []):
                if row.get("target") != TARGET or row.get(
                    "testlogs_relative_path"
                ) not in {
                    "codex-rs/windows-sandbox-rs/windows-sandbox-rs-unit-tests/test.log",
                    "codex-rs/windows-sandbox-rs/windows-sandbox-rs-unit-tests/test.xml",
                }:
                    continue
                relative = Path(row["archive_relative_path"])
                require(
                    not relative.is_absolute() and ".." not in relative.parts,
                    "unsafe collector member path",
                )
                file = path.parent / relative
                require(
                    file.resolve().is_relative_to(path.parent.resolve())
                    and not file.is_symlink(),
                    "collector member escapes its invocation",
                )
                body = file.read_bytes()
                require(
                    len(body) == row["bytes"]
                    and hashlib.sha256(body).hexdigest() == row["sha256"],
                    "collector member bytes do not match manifest",
                )
                suffix = Path(row["testlogs_relative_path"]).suffix
                require(suffix not in selected, "duplicate target log or XML")
                selected[suffix] = (body, {"path": str(file), **digest(body)})
            require(set(selected) == {".log", ".xml"}, "missing exact target log/XML")
            records.append((selected, {"path": str(path), **digest(path.read_bytes())}))
    require(
        len(records) == 1,
        f"expected one exact current target copy, found {len(records)}",
    )
    return records[0]


def target_terminal(console, expected):
    clean = ANSI.sub("", console.decode("utf-8", errors="strict")).replace("\r", "")
    lines = [
        line.strip() for line in clean.splitlines() if line.startswith(TARGET + " ")
    ]
    require(len(lines) == 1, "missing or ambiguous exact target summary")
    require(
        "cached" not in lines[0].lower() and "FLAKY" not in lines[0],
        "cached/retried target is not fresh evidence",
    )
    require(
        re.fullmatch(re.escape(TARGET) + r"\s+" + expected + r" in [0-9.]+s", lines[0])
        is not None,
        f"unexpected target terminal: {lines[0]}",
    )
    return lines[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--bash-executable", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    original = args.evidence.resolve(strict=True)
    require(
        original.is_relative_to(Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)),
        "evidence must be owned runner temp",
    )
    evidence = original / "acl-identity-counterfactual"
    evidence.mkdir(exist_ok=False)
    report = {
        "status": "NOT_STARTED",
        "physical_counterfactual_qualified": False,
        "physical_oracle_reached": False,
        "product_B11": "OPEN",
        "restored_exact_original_bytes": False,
    }
    mutated = False
    mutation_attempted = False
    error = None
    restore_error = None
    source = root / SOURCE
    original_bytes = None
    negative_bytes = None
    entry = None
    head = git(root, "rev-parse", "HEAD").decode().strip()
    try:
        bash = git_bash_record(args.bash_executable)
        save(evidence, "git-bash-executable.json", bash)
        entry = source_guard(root, head, POSITIVE, False)
        save(evidence, "source-entry.json", entry)
        require(
            git(root, "show", f"HEAD:{SOURCE}")
            == canonical(source.read_bytes(), POSITIVE, SOURCE),
            "positive source is not the checked-out commit's blob",
        )
        require(
            git(
                root,
                "show",
                "HEAD:.github/scripts/run_b11_acl_identity_counterfactual.py",
            ).replace(b"\r\n", b"\n")
            == Path(__file__).read_bytes().replace(b"\r\n", b"\n"),
            "counterfactual script differs from checkout",
        )
        original_status = int(
            (original / "original-bazel-exit-code.txt").read_text().strip()
        )
        require(
            original_status in {0, 3},
            "original target did not reach ordinary test completion",
        )
        require(
            int((original / "console-copy-exit-code.txt").read_text().strip()) == 0,
            "original full console copy failed",
        )
        require(
            (original / "source-head-tree.txt").read_text().splitlines()
            == [head, entry["head_tree"]],
            "original target source identity differs from this checkout",
        )
        require(
            not (original / "source-status-before.txt").read_text().strip()
            and not (original / "source-status-after.txt").read_text().strip(),
            "original target did not retain a clean tracked checkout",
        )
        original_console = (original / "bazel-console.log").read_bytes()
        original_summary = target_terminal(
            original_console, "PASSED" if original_status == 0 else "FAILED"
        )
        archive = Path(os.environ["CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR"]).resolve(
            strict=True
        )
        require(
            archive.is_relative_to(
                Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
            ),
            "original archive is outside runner temp",
        )
        positive, positive_manifest = retained_log(
            archive, head, entry["head_tree"], False
        )
        positive_text = ANSI.sub(
            "", positive[".log"][0].decode("utf-8", errors="strict")
        ).replace("\r", "")
        # The current unfiltered target may report multiple launcher batches.
        # Every libtest summary retains the complete compiled roster size, including
        # its filtered entries; use that real inventory instead of the old 156.
        whole_summaries = re.findall(
            r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in ([0-9.]+)s$",
            positive_text,
            re.MULTILINE,
        )
        whole_totals = {
            sum(int(value) for value in row[1:6]) for row in whole_summaries
        }
        require(
            len(whole_totals) == 1 and next(iter(whole_totals)) > 0,
            "original whole target has no unambiguous compiled roster",
        )
        compiled_roster_size = next(iter(whole_totals))
        report["original_compiled_roster_size"] = compiled_roster_size
        report["original_libtest_summaries"] = whole_summaries
        required_cases = [
            CASE,
            "acl::tests::acl_write_access_tests::existing_native_deny_does_not_require_write_dac",
            "acl::tests::native_normalized_directory_and_file_denies_repeat_without_any_acl_change",
            "token::tests::partial_delete_deny_is_repaired_before_native_workspace_writes",
        ]
        for required in required_cases:
            require(
                f"---- {required} stdout ----" not in positive_text,
                f"required case failed in the original whole target: {required}",
            )
        # Concurrent observation output can split a passing libtest line. Never
        # reconstruct it: obtain one fresh exact result for each original case.
        report["positive_scopes"] = []
        for number, required in enumerate(required_cases, 1):
            scope = evidence / f"positive-{number:02d}"
            scope.mkdir()
            positive_before = source_guard(root, head, POSITIVE, False)
            require(
                positive_before == entry,
                "source/index/locks changed before exact positive",
            )
            save(scope, "source-before.json", positive_before)
            positive_archive = scope / "bazel-execution-logs"
            positive_archive.mkdir()
            positive_env = bazel_environment(positive_archive)
            positive_argv = [
                bash["path"],
                "./.github/scripts/run-bazel-ci.sh",
                "--print-failed-action-summary",
                "--print-failed-test-logs",
                "--windows-msvc-host-platform",
                "--remote-download-toplevel",
                "--",
                "test",
                "--platforms=//:windows_x86_64_msvc",
                "--skip_incompatible_explicit_targets",
                "--test_tag_filters=-argument-comment-lint",
                "--test_verbose_timeout_warnings",
                "--test_output=all",
                f"--build_metadata=COMMIT_SHA={os.environ['GITHUB_SHA']}",
                "--build_metadata=TAG_b11_observation_only=true",
                "--build_metadata=TAG_b11_identity_positive=true",
                "--nocache_test_results",
                "--flaky_test_attempts=1",
                f"--test_arg={required}",
                "--test_arg=--exact",
                "--",
                TARGET,
            ]
            save(
                scope,
                "command.json",
                {
                    "argv": positive_argv,
                    "cwd": str(root),
                    "case": required,
                    "source": positive_before,
                    "scope": "One exact original positive, once; the whole-target result is retained.",
                },
            )
            positive_started = time.monotonic()
            with (scope / "console.log").open("wb") as console_file:
                positive_result = subprocess.run(
                    positive_argv,
                    cwd=root,
                    env=positive_env,
                    stdout=console_file,
                    stderr=subprocess.STDOUT,
                    check=False,
                )
            save(
                scope,
                "command-terminal.json",
                {
                    "exit_code": positive_result.returncode,
                    "elapsed_seconds": time.monotonic() - positive_started,
                },
            )
            positive_after = source_guard(root, head, POSITIVE, False)
            save(scope, "source-after.json", positive_after)
            require(
                positive_after == positive_before,
                "exact positive changed source/index/locks",
            )
            require(
                positive_result.returncode == 0, f"exact positive failed: {required}"
            )
            positive_summary = target_terminal(
                (scope / "console.log").read_bytes(), "PASSED"
            )
            exact, exact_manifest = retained_log(
                positive_archive, head, entry["head_tree"], False
            )
            exact_log = ANSI.sub(
                "", exact[".log"][0].decode("utf-8", errors="strict")
            ).replace("\r", "")
            exact_summaries = re.findall(
                r"^test result: (.+)$", exact_log, re.MULTILINE
            )
            require(
                len(exact_summaries) == 1
                and re.fullmatch(
                    rf"ok\. 1 passed; 0 failed; 0 ignored; 0 measured; {compiled_roster_size - 1} filtered out; finished in [0-9.]+s",
                    exact_summaries[0],
                )
                is not None,
                f"exact positive must run one nonignored original case: {required}",
            )
            require(
                not re.findall(r"^---- (.+) stdout ----$", exact_log, re.MULTILINE),
                "exact positive has a failed-test header",
            )
            exact_xml = ET.fromstring(exact[".xml"][0])
            exact_cases = exact_xml.findall(".//testcase")
            require(
                len(exact_cases) == 1
                and exact_cases[0].get("status") == "run"
                and not exact_cases[0].findall("error")
                and not exact_cases[0].findall("failure")
                and not exact_cases[0].findall("skipped"),
                "exact positive has a non-success outer XML result",
            )
            qualified = {
                "case": required,
                "status": "EXACT_POSITIVE_QUALIFIED",
                "attempts": 1,
                "target_summary": positive_summary,
                "collector_manifest": exact_manifest,
                "files": {k: v[1] for k, v in exact.items()},
                "source": positive_after,
            }
            save(scope, "qualification.json", qualified)
            report["positive_scopes"].append(qualified)
        save(
            evidence,
            "positive-prerequisites.json",
            {
                "original_exit_code": original_status,
                "original_summary": original_summary,
                "console": digest(original_console),
                "collector_manifest": positive_manifest,
                "files": {k: v[1] for k, v in positive.items()},
                "exact_individual_scopes": report["positive_scopes"],
                "scope_limit": "Four exact positive records supplement the unchanged whole target; no interleaved PASS is reconstructed.",
            },
        )

        original_bytes = source.read_bytes()
        positive_body = canonical(original_bytes, POSITIVE, SOURCE)
        require(positive_body.count(CHECK) == 1, "identity enforcement is not unique")
        negative_body = positive_body.replace(CHECK, IGNORED_CHECK)
        require(
            digest(negative_body)["git_blob"] == NEGATIVE,
            "negative source is not the approved blob",
        )
        negative_bytes = (
            negative_body
            if original_bytes == positive_body
            else negative_body.replace(b"\n", b"\r\n")
        )
        (evidence / "positive-source.original").write_bytes(original_bytes)
        (evidence / "negative-source.original").write_bytes(negative_bytes)
        mutation_attempted = True
        replace_owned_source(source, negative_bytes)
        mutated = True
        before = source_guard(root, head, NEGATIVE, True)
        require(
            before["index_entries"] == entry["index_entries"]
            and before["locks"] == entry["locks"],
            "index/locks changed",
        )
        save(evidence, "source-negative-before.json", before)
        negative_archive = evidence / "bazel-execution-logs"
        negative_archive.mkdir()
        env = bazel_environment(negative_archive)
        argv = [
            bash["path"],
            "./.github/scripts/run-bazel-ci.sh",
            "--print-failed-action-summary",
            "--print-failed-test-logs",
            "--windows-msvc-host-platform",
            "--remote-download-toplevel",
            "--",
            "test",
            "--platforms=//:windows_x86_64_msvc",
            "--skip_incompatible_explicit_targets",
            "--test_tag_filters=-argument-comment-lint",
            "--test_verbose_timeout_warnings",
            "--test_output=all",
            f"--build_metadata=COMMIT_SHA={os.environ['GITHUB_SHA']}",
            "--build_metadata=TAG_b11_observation_only=true",
            "--build_metadata=TAG_b11_identity_counterfactual=true",
            "--nocache_test_results",
            "--flaky_test_attempts=1",
            f"--test_arg={CASE}",
            "--test_arg=--exact",
            "--",
            TARGET,
        ]
        save(
            evidence,
            "negative-command.json",
            {
                "argv": argv,
                "cwd": str(root),
                "source": before,
                "scope": "One new physical case only; original full-target command and its exit remain unchanged.",
            },
        )
        started = time.monotonic()
        with (evidence / "negative-console.log").open("wb") as console_file:
            result = subprocess.run(
                argv,
                cwd=root,
                env=env,
                stdout=console_file,
                stderr=subprocess.STDOUT,
                check=False,
            )
        save(
            evidence,
            "negative-command-terminal.json",
            {
                "exit_code": result.returncode,
                "elapsed_seconds": time.monotonic() - started,
            },
        )
        after = source_guard(root, head, NEGATIVE, True)
        save(evidence, "source-negative-after.json", after)
        require(
            after == before, "negative execution changed guarded source/index/locks"
        )
        require(
            result.returncode == 3,
            "negative command must be an ordinary Bazel test failure",
        )
        target_terminal((evidence / "negative-console.log").read_bytes(), "FAILED")
        negative, negative_manifest = retained_log(
            negative_archive, head, entry["head_tree"], True
        )
        log = ANSI.sub(
            "", negative[".log"][0].decode("utf-8", errors="strict")
        ).replace("\r", "")
        require(
            log.splitlines().count(MARKER) == 1,
            "missing unique physical replacement marker",
        )
        headers = re.findall(r"^---- (.+) stdout ----$", log, re.MULTILINE)
        require(headers == [CASE], "wrong or additional failed test case")
        require(
            re.search(
                r"^thread '"
                + re.escape(CASE)
                + r"'(?: \([0-9]+\))? panicked at (?:codex-rs[\\/])?windows-sandbox-rs[\\/]src[\\/]acl_identity_repair_tests\.rs:50:9:$",
                log,
                re.MULTILINE,
            )
            is not None,
            "wrong physical assertion location",
        )
        require(ASSERTION in log, "wrong assertion message")
        summaries = re.findall(r"^test result: (.+)$", log, re.MULTILINE)
        require(
            len(summaries) == 1
            and re.fullmatch(
                rf"FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; {compiled_roster_size - 1} filtered out; finished in [0-9.]+s",
                summaries[0],
            )
            is not None,
            "negative must execute precisely one original new case without an ignored test or retry",
        )
        xml = ET.fromstring(negative[".xml"][0])
        cases = xml.findall(".//testcase")
        require(
            len(cases) == 1 and cases[0].get("status") == "run",
            "unexpected outer test XML",
        )
        failures = cases[0].findall("error")
        require(
            len(failures) == 1
            and failures[0].get("message") == "exited with error code 101"
            and not cases[0].findall("failure")
            and not cases[0].findall("skipped"),
            "negative must end at ordinary libtest assertion exit 101, not timeout/unknown exit",
        )
        report.update(
            status="PHYSICAL_ORACLE_REACHED_PENDING_RESTORE",
            physical_counterfactual_qualified=True,
            physical_oracle_reached=True,
            negative_collector_manifest=negative_manifest,
            negative_files={k: v[1] for k, v in negative.items()},
        )
    except Exception as exc:
        error = repr(exc)
    finally:
        if mutation_attempted:
            try:
                current = source.read_bytes()
                require(
                    current in {negative_bytes, original_bytes},
                    "refusing to overwrite an unexpected source during restore",
                )
                before_restore = source_guard(
                    root,
                    head,
                    NEGATIVE if current == negative_bytes else POSITIVE,
                    current == negative_bytes,
                )
                save(evidence, "source-before-restore.json", before_restore)
                require(
                    before_restore["index_entries"] == entry["index_entries"]
                    and before_restore["locks"] == entry["locks"],
                    "refusing restore after index/lock drift",
                )
                replace_owned_source(source, original_bytes)
                require(
                    source.read_bytes() == original_bytes,
                    "positive source did not restore byte-for-byte",
                )
                final = source_guard(root, head, POSITIVE, False)
                save(evidence, "source-restored.json", final)
                require(final == entry, "final source/index/locks differ from entry")
                report["restored_exact_original_bytes"] = True
            except Exception as exc:
                restore_error = repr(exc)
        report.update(
            error=error,
            restore_error=restore_error,
            source_mutated=mutated,
            source_mutation_attempted=mutation_attempted,
            original_target_exit_code_unchanged=True,
            hard_cancellation_restore_guaranteed=False,
        )
        if (
            error is None
            and restore_error is None
            and report["physical_counterfactual_qualified"]
            and report["restored_exact_original_bytes"]
        ):
            report["status"] = "VALID_NEGATIVE_AND_EXACT_RESTORE"
        else:
            report["status"] = "INVALID_OR_NOT_RUN"
            report["physical_counterfactual_qualified"] = False
        save(evidence, "counterfactual-terminal.json", report)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "VALID_NEGATIVE_AND_EXACT_RESTORE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
