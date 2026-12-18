"""Synthetic verifier tests. These are never Windows execution evidence."""

import contextlib
import copy
import io
import json
import os
import subprocess
import tempfile
import tomllib
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import run_aux_mask as audit

RUN_ID = "6e97ca08-1715-4810-a42f-b4e679d826ae"


def complete_log(executable=r"C:\synthetic path\aux.exe"):
    encoded = executable.encode("utf-16-be").hex()
    lines = [
        f"HEPTA_AUX_IDENTITY run_id={RUN_ID} compiled_binary_id={audit.BINARY} "
        f"executable_utf16={encoded}"
    ]
    for scenario, mask in audit.ROWS:
        opened = scenario == "NullTarget" or (scenario != "Neither" and mask != 0)
        error, exists, granted = (
            ("0", "false", "1114240") if opened else ("5", "true", "unknown")
        )
        fields = (
            "query_status=0x00000000 query_bytes=56 closed=true close_error=0"
            if opened
            else "query_status=not_opened query_bytes=0 closed=not_opened"
        )
        prefix = f"scenario={scenario} auxiliary=0x{mask:08x}"
        lines.append(
            f"HEPTA_AUX_OPEN {prefix} requested=0x00010000 flags=0x42200000 "
            f"error={error} granted={granted} {fields}"
        )
        lines.append(
            f"HEPTA_AUX_RESULT {prefix} delete_api=RemoveDirectoryW "
            f"delete_error=Some({error}) target_exists=Ok({exists}) "
            "token=synthetic-fixture objects=synthetic-fixture"
        )
        baseline = (
            "same"
            if mask == 0 and scenario in {"Target", "NullParent"}
            else "not_applicable"
        )
        lines.append(
            f"HEPTA_AUX_ROW {prefix} open_error={error} granted={granted} "
            f"delete_error={error} target_exists={exists} same_token=true "
            "parent_descriptor_equal=true parent_metadata_equal=true "
            "surviving_target_unchanged=true namespace_exact=true no_parent_handle=true "
            f"cleanup_complete=true control_ok=true baseline={baseline}"
        )
    lines.extend(
        [
            "HEPTA_AUX_COMPLETE attempts=17 completed=17 qualifies_original_matrix=false",
            f"PASS [ 0.123s] {audit.BINARY} {audit.CASE}",
            "Summary [ 0.123s] 1 test run: 1 passed, 0 skipped",
        ]
    )
    return "\n".join(lines) + "\n"


def junit(child="", run_id=RUN_ID):
    return (
        f'<testsuites uuid="{run_id}" tests="1" failures="0" errors="0">'
        f'<testsuite name="{audit.BINARY}" tests="1">'
        f'<testcase classname="{audit.BINARY}" name="{audit.CASE}">{child}</testcase>'
        "</testsuite></testsuites>"
    ).encode()


class ReceiptTests(unittest.TestCase):
    def test_complete_diagnostic_never_qualifies_original_matrix(self):
        result = audit.verify_log(complete_log())
        self.assertTrue(result["diagnostic_complete"])
        self.assertFalse(result["qualifies_original_matrix"])
        self.assertEqual(len(result["rows"]), 17)
        self.assertEqual(audit.verify_junit(junit(), result)["tests"], 1)

    def test_row_and_open_cardinality_are_exact(self):
        lines = complete_log().splitlines()
        for marker in ("HEPTA_AUX_OPEN", "HEPTA_AUX_ROW", "HEPTA_AUX_RESULT"):
            index = next(i for i, line in enumerate(lines) if line.startswith(marker))
            for malformed in (
                lines[:index] + lines[index + 1 :],
                lines + [lines[index]],
            ):
                with self.subTest(marker=marker, count=len(malformed)):
                    with self.assertRaises(RuntimeError):
                        audit.verify_log("\n".join(malformed))

    def test_unknown_or_duplicate_fields_are_rejected(self):
        for old, new in (
            ("same_token=true", "same_token=true same_token=true"),
            ("same_token=true", "same_token=true extra=true"),
            ("requested=0x00010000", "requested=0x00110080"),
        ):
            with self.subTest(change=new), self.assertRaises(RuntimeError):
                audit.verify_log(complete_log().replace(old, new, 1))

    def test_query_and_close_must_succeed(self):
        for old, new in (
            ("query_bytes=56", "query_bytes=0"),
            ("closed=true", "closed=false"),
            ("query_status=0x00000000", "query_status=0xc0000001"),
        ):
            with self.subTest(change=new), self.assertRaises(RuntimeError):
                audit.verify_log(complete_log().replace(old, new, 1))

    def test_runtime_identity_and_native_success_are_required(self):
        for old, new in (
            (f"binary_id={audit.BINARY}", "binary_id=unrelated"),
            (f"PASS [ 0.123s] {audit.BINARY}", f"FAIL [ 0.123s] {audit.BINARY}"),
            ("completed=17", "completed=16"),
            ("qualifies_original_matrix=false", "qualifies_original_matrix=true"),
        ):
            with (
                self.subTest(change=new),
                self.assertRaises((RuntimeError, ValueError)),
            ):
                audit.verify_log(complete_log().replace(old, new, 1))

    def test_namespace_descriptor_and_cleanup_fail_closed(self):
        for field in (
            "same_token",
            "parent_descriptor_equal",
            "parent_metadata_equal",
            "surviving_target_unchanged",
            "namespace_exact",
            "no_parent_handle",
            "cleanup_complete",
            "control_ok",
        ):
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                audit.verify_log(
                    complete_log().replace(field + "=true", field + "=false", 1)
                )

    def test_original_win32_api_and_raw_error_are_required(self):
        for old, new in (
            ("delete_api=RemoveDirectoryW", "delete_api=NtSetInformationFile"),
            ("delete_error=Some(5)", "delete_error=Some(87)"),
            ("target_exists=Ok(true)", "target_exists=Ok(false)"),
        ):
            with self.subTest(change=new), self.assertRaises(RuntimeError):
                audit.verify_log(complete_log().replace(old, new, 1))

    def test_historical_baseline_change_is_explicit_not_a_matrix_pass(self):
        log = complete_log()
        log = log.replace(
            "delete_error=Some(5) target_exists=Ok(true)",
            "delete_error=Some(0) target_exists=Ok(false)",
            1,
        )
        log = log.replace(
            "delete_error=5 target_exists=true", "delete_error=0 target_exists=false", 1
        )
        log = log.replace("baseline=same", "baseline=changed", 1)
        result = audit.verify_log(log)
        self.assertEqual(result["rows"][0]["baseline"], "changed")
        self.assertFalse(result["qualifies_original_matrix"])

    def test_negative_control_cannot_be_relabelled_as_complete(self):
        lines = complete_log().splitlines()
        for index, line in enumerate(lines):
            if "scenario=Neither auxiliary=0x00000000" not in line:
                continue
            if line.startswith("HEPTA_AUX_OPEN"):
                lines[index] = line.replace(
                    "error=5 granted=unknown", "error=0 granted=65536"
                ).replace(
                    "query_status=not_opened query_bytes=0 closed=not_opened",
                    "query_status=0x00000000 query_bytes=56 closed=true close_error=0",
                )
            elif line.startswith("HEPTA_AUX_RESULT"):
                lines[index] = line.replace("Some(5)", "Some(0)").replace(
                    "Ok(true)", "Ok(false)"
                )
            elif line.startswith("HEPTA_AUX_ROW"):
                lines[index] = line.replace(
                    "open_error=5 granted=unknown", "open_error=0 granted=65536"
                ).replace(
                    "delete_error=5 target_exists=true",
                    "delete_error=0 target_exists=false",
                )
        with self.assertRaises(RuntimeError):
            audit.verify_log("\n".join(lines))

    def test_junit_rejects_stale_run_skips_reruns_and_other_cases(self):
        result = audit.verify_log(complete_log())
        bad = [
            junit(run_id="00000000-0000-4000-8000-000000000001"),
            junit("<skipped/>"),
            junit("<failure/>"),
            junit("<rerunFailure/>"),
            junit().replace(audit.CASE.encode(), b"another_test"),
        ]
        for raw in bad:
            with self.subTest(raw=raw), self.assertRaises(RuntimeError):
                audit.verify_junit(raw, result)

    def test_duplicate_json_keys_are_rejected(self):
        with self.assertRaises(RuntimeError):
            audit.unique_json('{"test-count":0,"test-count":1}')

    def test_fresh_inventory_binds_manifest_target_case_and_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            here = Path(directory) / "qualification"
            probe = here / "probe"
            probe.mkdir(parents=True)
            binary = Path(directory) / "target/aux.exe"
            binary.parent.mkdir()
            binary.write_bytes(b"synthetic unit-test fixture, not an executable")
            package_id = "path+synthetic#codex-windows-delete-boundary-probe@0.0.0"
            metadata = {
                "packages": [
                    {
                        "name": audit.base.PACKAGE,
                        "id": package_id,
                        "manifest_path": str(probe / "Cargo.toml"),
                        "targets": [
                            {
                                "name": "aux_mask",
                                "kind": ["test"],
                                "src_path": str(probe / "aux_mask.rs"),
                            }
                        ],
                    }
                ],
                "target_directory": str(binary.parent),
            }
            suite = {
                "binary-id": audit.BINARY,
                "binary-name": "aux_mask",
                "kind": "test",
                "binary-path": str(binary),
                "package-id": package_id,
                "package-name": audit.base.PACKAGE,
                "build-platform": "target",
                "cwd": str(probe),
                "status": "listed",
                "testcases": {
                    audit.CASE: {
                        "ignored": False,
                        "filter-match": {"status": "matches"},
                    }
                },
            }
            inventory = {
                "test-count": 1,
                "rust-suites": {audit.BINARY: suite},
                "rust-build-meta": {"target-directory": str(binary.parent)},
            }
            with (
                patch.object(audit.base, "HERE", here),
                patch.dict(os.environ, {"CARGO_TARGET_DIR": str(binary.parent)}),
            ):
                self.assertEqual(
                    audit.binding(metadata, inventory)["bytes"], binary.stat().st_size
                )
                for field, bad in (
                    ("package-id", "another-owner"),
                    ("kind", "lib"),
                    ("binary-name", "native_open"),
                    ("status", "skipped"),
                    ("cwd", str(Path(directory))),
                ):
                    mutated = copy.deepcopy(inventory)
                    mutated["rust-suites"][audit.BINARY][field] = bad
                    with self.subTest(field=field), self.assertRaises(RuntimeError):
                        audit.binding(metadata, mutated)
                for case in (
                    {"ignored": True, "filter-match": {"status": "matches"}},
                    {"ignored": False, "filter-match": {"status": "mismatch"}},
                ):
                    mutated = copy.deepcopy(inventory)
                    mutated["rust-suites"][audit.BINARY]["testcases"][audit.CASE] = case
                    with self.subTest(case=case), self.assertRaises(RuntimeError):
                        audit.binding(metadata, mutated)
                binary.write_bytes(b"new bytes")
                self.assertNotEqual(
                    audit.binding(metadata, inventory)["sha256"],
                    audit.base.sha(b"synthetic unit-test fixture, not an executable"),
                )

    def test_runtime_image_is_bound_to_inventory_file_and_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "actual image.exe"
            binary.write_bytes(b"synthetic image bytes")
            observations = audit.verify_log(complete_log(str(binary)))
            bound = {
                "binary_id": audit.BINARY,
                "test": audit.CASE,
                "path": str(binary),
                "bytes": binary.stat().st_size,
                "sha256": audit.base.sha(binary.read_bytes()),
            }
            self.assertEqual(
                audit.verify_runtime_binary(observations, bound)["sha256"],
                bound["sha256"],
            )
            other = Path(directory) / "same bytes different image.exe"
            other.write_bytes(binary.read_bytes())
            for executable in (
                str(other),
                str(binary.with_suffix(".missing")),
                "aux.exe",
            ):
                changed = dict(observations, executable=executable)
                with (
                    self.subTest(executable=executable),
                    self.assertRaises(RuntimeError),
                ):
                    audit.verify_runtime_binary(changed, bound)
            for field, value in (
                ("binary_id", "another-target"),
                ("test", "another-test"),
            ):
                with self.subTest(field=field), self.assertRaises(RuntimeError):
                    audit.verify_runtime_binary(
                        dict(observations, **{field: value}), bound
                    )
            binary.write_bytes(b"changed after inventory")
            with self.assertRaises(RuntimeError):
                audit.verify_runtime_binary(observations, bound)

    def test_runtime_image_encoding_is_exact_and_fail_closed(self):
        executable = "C:\\owned space\\image-\u03bb.exe"
        log = complete_log(executable)
        self.assertEqual(audit.verify_log(log)["executable"], executable)
        encoded = executable.encode("utf-16-be").hex()
        for invalid in ("00", "xyz", "d800", "0000"):
            with (
                self.subTest(invalid=invalid),
                self.assertRaises((RuntimeError, ValueError)),
            ):
                audit.verify_log(log.replace(encoded, invalid, 1))
        for changed in (
            log.replace(" compiled_binary_id=" + audit.BINARY, "", 1),
            log + log.splitlines()[0] + "\n",
        ):
            with self.assertRaises(RuntimeError):
                audit.verify_log(changed)

    def test_junit_uses_pinned_workspace_store_not_cargo_target(self):
        with tempfile.TemporaryDirectory() as directory:
            here = Path(directory)
            workspace = here / "probe"
            workspace.mkdir()
            metadata = {
                "workspace_root": str(workspace),
                "target_directory": str(here / "other"),
            }
            profile = {
                "profile": {
                    "default": {"junit": {"path": "junit.xml"}},
                    "local": {"inherits": "default", "junit": {"path": "junit.xml"}},
                }
            }
            with patch.object(audit.base, "HERE", here):
                self.assertEqual(
                    audit.junit_path(metadata, profile),
                    workspace / "target/nextest/local/junit.xml",
                )
                for changed in (
                    dict(profile, store={"dir": "elsewhere"}),
                    {
                        "profile": {
                            "default": profile["profile"]["default"],
                            "local": {"inherits": "default"},
                        }
                    },
                    {
                        "profile": {
                            "default": {"junit": {"path": "other.xml"}},
                            "local": profile["profile"]["local"],
                        }
                    },
                ):
                    with self.subTest(profile=changed), self.assertRaises(RuntimeError):
                        audit.junit_path(metadata, changed)
                with self.assertRaises(RuntimeError):
                    audit.junit_path(dict(metadata, workspace_root=str(here)), profile)

    def test_checked_in_local_profile_explicitly_enables_junit(self):
        profile = tomllib.loads((Path(__file__).parent / "probe/nextest.toml").read_text())
        self.assertEqual(profile["profile"]["default"]["slow-timeout"],
                         {"period": "30s", "terminate-after": 2})
        self.assertEqual(profile["profile"]["default"]["retries"], 0)
        self.assertEqual(profile["profile"]["local"],
                         {"inherits": "default", "junit": {"path": "junit.xml"}})
        metadata = {"workspace_root": str(audit.base.HERE / "probe")}
        self.assertEqual(audit.junit_path(metadata, profile),
                         audit.base.HERE / "probe/target/nextest/local/junit.xml")
        missing_local_path = copy.deepcopy(profile)
        del missing_local_path["profile"]["local"]["junit"]
        with self.assertRaises(RuntimeError):
            audit.junit_path(metadata, missing_local_path)
        wrong_local_path = copy.deepcopy(profile)
        wrong_local_path["profile"]["local"]["junit"]["path"] = "another.xml"
        with self.assertRaises(RuntimeError):
            audit.junit_path(metadata, wrong_local_path)


    def test_only_generated_junit_is_ignored_and_source_guard_stays_strict(self):
        relative = Path("qualification/windows-delete-authorization-20261125/probe")
        policy_path = relative / ".gitignore"
        self.assertIn(policy_path.as_posix(), audit.base.SOURCES)
        policy = (Path(__file__).parent / "probe/.gitignore").read_bytes()
        rules = [line for line in policy.decode().splitlines()
                 if line and not line.startswith("#")]
        self.assertEqual(rules, ["/target/nextest/local/junit.xml"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            probe = root / relative
            probe.mkdir(parents=True)
            (probe / ".gitignore").write_bytes(policy)
            source = probe / "lib.rs"
            source.write_text("// tracked source fixture\n")

            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "core.excludesFile=", "-c", "core.autocrlf=false",
                     "-c", "core.hooksPath=" + str(root / "no-hooks"),
                     "-c", "commit.gpgSign=false", "-c", "user.name=Fixture",
                     "-c", "user.email=fixture@example.invalid", *args],
                    cwd=root, text=True,
                ).strip()

            git("init", "--quiet")
            git("add", "--", policy_path.as_posix(), (relative / "lib.rs").as_posix())
            git("commit", "--quiet", "-m", "Synthetic source guard fixture")
            report = probe / "target/nextest/local/junit.xml"
            report.parent.mkdir(parents=True)
            report.write_bytes(b"synthetic report, never native evidence")
            self.assertEqual(git("status", "--porcelain", "--untracked-files=all"), "")
            for other in (
                "target/nextest/local/other.xml", "target/nextest/ci/junit.xml",
                "target/nextest/local/junit.xml.extra", "target/unknown.exe",
                "elsewhere/target/nextest/local/junit.xml",
            ):
                with self.subTest(other=other):
                    path = probe / other
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b"unexpected generated file")
                    self.assertIn((relative / other).as_posix(),
                                  git("status", "--porcelain", "--untracked-files=all"))
                    path.unlink()
            # Ignore patterns never excuse a mutation to a tracked source/policy.
            for path in (source, probe / ".gitignore"):
                old = path.read_bytes()
                path.write_bytes(old + b"changed\n")
                self.assertIn(path.relative_to(root).as_posix(),
                              git("status", "--porcelain", "--untracked-files=all"))
                path.write_bytes(old)
            # Even a force-tracked file at the report path remains protected.
            git("add", "--force", "--", report.relative_to(root).as_posix())
            git("commit", "--quiet", "-m", "Synthetic tracked output fixture")
            report.write_bytes(b"changed tracked report")
            self.assertIn(report.relative_to(root).as_posix(),
                          git("status", "--porcelain", "--untracked-files=all"))


class FailureReceiptTests(unittest.TestCase):
    def native_preflight_failure(self, after):
        before = {"head": "synthetic-head", "tree": "synthetic-tree",
                  "parents": [], "status": "", "sha256": {}}
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory) / "hepta-delete-evidence"
            calls = []

            def version(args, destination, name):
                calls.append(args)
                self.assertIn(name, {"rustc", "cargo"})
                raw = ("release: 1.96.0\nhost: x86_64-pc-windows-msvc\n"
                       if name == "rustc" else "synthetic Cargo identity\n")
                (destination / (name + ".log")).write_text(raw)
                return {"command": args, "exit_code": 0, "log": name + ".log"}

            environment = types.SimpleNamespace(
                name="nt", environ={"RUNNER_TEMP": directory,
                                    "EXPECTED_HEAD": before["head"]})
            with (
                patch.object(audit.base, "os", environment),
                patch.object(audit.base, "identity", side_effect=[before, after]),
                patch.object(audit.base, "command", side_effect=version),
                patch.object(audit.base, "external_packages",
                             side_effect=[{("old",)}, {("current",)}]),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                code = audit.base.main()
            receipt = json.loads((evidence / "receipt.json").read_text())
        self.assertEqual(code, 1)
        self.assertFalse(receipt["qualified"])
        self.assertEqual(receipt["error"],
                         "RuntimeError: probe package identities do not match the production lock")
        self.assertEqual(calls, [["rustc", "-Vv"], ["cargo", "-V"]])
        return before, receipt

    def test_preflight_failure_retains_equal_source_without_native_dispatch(self):
        after = {"head": "synthetic-head", "tree": "synthetic-tree",
                 "parents": [], "status": "", "sha256": {}}
        before, receipt = self.native_preflight_failure(after)
        self.assertEqual(receipt["before"], before)
        self.assertEqual(receipt["after"], before)
        self.assertNotIn("postflight_error", receipt)

    def test_postflight_failure_keeps_primary_error_and_cannot_qualify(self):
        for after in ({"head": "different"}, RuntimeError("source read failed")):
            with self.subTest(after=after):
                _, receipt = self.native_preflight_failure(after)
                self.assertIn("postflight_error", receipt)

    def test_auxiliary_rejects_incomplete_original_receipt_without_key_error(self):
        before = {"head": "synthetic-head", "tree": "synthetic-tree",
                  "parents": [], "status": "", "sha256": {}}
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory) / "hepta-delete-evidence"
            evidence.mkdir()
            primary = {"before": before, "qualified": False,
                       "error": "RuntimeError: original lock mismatch", "commands": []}
            original = (json.dumps(primary) + "\n").encode()
            (evidence / "receipt.json").write_bytes(original)
            environment = types.SimpleNamespace(
                name="nt", environ={"RUNNER_TEMP": directory,
                                    "EXPECTED_HEAD": before["head"]})
            with (
                patch.object(audit, "os", environment),
                patch.object(audit, "source_identity", return_value=before),
                patch.object(audit.base, "identity", return_value=before),
                patch.object(audit, "capture_json") as capture,
                patch.object(audit.base, "command") as native,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(audit.main(), 1)
            capture.assert_not_called()
            native.assert_not_called()
            self.assertEqual((evidence / "receipt.json").read_bytes(), original)
            receipt = json.loads((evidence / "aux-mask/receipt.json").read_text())
            self.assertEqual(receipt["error"],
                             "RuntimeError: original run lacks complete before/after source receipts")
            self.assertEqual(receipt["original_error"], primary["error"])
            self.assertEqual(receipt["after"], before)
            self.assertFalse(receipt["diagnostic_complete"])
            self.assertFalse(receipt["qualifies_original_matrix"])


if __name__ == "__main__":
    unittest.main()
