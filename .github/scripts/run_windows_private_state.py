#!/usr/bin/env python3
"""Require native Windows private-state, identity, publication and TLS evidence."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET


PACKAGE = "codex-utils-windows-private-state"
MINIMUM_SUITE_TESTS = {
    PACKAGE: 41,
    f"{PACKAGE}::native_owner_lock": 4,
    f"{PACKAGE}::native_principal": 4,
    f"{PACKAGE}::native_volume": 4,
}
NATIVE_TARGETS = {
    "x86_64-pc-windows-msvc": "X64",
    "aarch64-pc-windows-msvc": "Arm64",
}
TLS_SOURCE_PATH = "third_party/native-tls-0.2.14-source-chain"
TLS_FILTER = "test(tls_backend_fallback::tests::) | test(route_aware_client_pool::tls_fallback_tests::)"
TLS_REQUIRED_TESTS = frozenset(
    [
        "route_aware_client_pool::tls_fallback_tests::alert_drain_tests::protocol_alert_survives_a_large_client_hello_without_tcp_reset",
        "route_aware_client_pool::tls_fallback_tests::default_pool_does_not_retry_a_native_tls_protocol_failure",
        "route_aware_client_pool::tls_fallback_tests::does_not_retry_a_cached_rustls_tls_protocol_failure",
        "route_aware_client_pool::tls_fallback_tests::does_not_retry_a_non_replayable_streaming_request",
        "route_aware_client_pool::tls_fallback_tests::retries_a_native_tls_failure_after_another_request_caches_rustls",
        "route_aware_client_pool::tls_fallback_tests::retries_a_native_tls_protocol_failure_once_with_rustls",
        "route_aware_client_pool::tls_fallback_tests::retries_a_tls_protocol_failure_when_request_url_contains_certificate_markers",
        "route_aware_client_pool::tls_fallback_tests::successful_rustls_fallback_replays_the_request_and_reuses_the_destination",
        "tls_backend_fallback::tests::cached_rustls_clients_are_reused_for_the_same_outbound_route",
        "tls_backend_fallback::tests::cached_rustls_destinations_remain_bounded_while_sharing_a_route_client",
        "tls_backend_fallback::tests::certificate_error_around_a_schannel_handshake_status_vetoes_fallback",
        "tls_backend_fallback::tests::certificate_errors_in_an_error_source_never_enable_fallback",
        "tls_backend_fallback::tests::evicting_a_destination_removes_its_unshared_route_client",
        "tls_backend_fallback::tests::recognizes_platform_specific_tls_protocol_negotiation_failures",
        "tls_backend_fallback::tests::recognizes_schannel_protocol_version_error_codes",
        "tls_backend_fallback::tests::recognizes_structured_schannel_handshake_message_errors",
        "tls_backend_fallback::tests::rustls_fallback_decisions_are_scoped_to_origin_and_outbound_route",
        "tls_backend_fallback::tests::schannel_handshake_text_and_certificate_statuses_do_not_enable_fallback",
    ]
)


PRIVATE_STATE_REQUIRED_TESTS = frozenset(
    [
        "actual_cold_missing_marker_and_nonempty_marker_never_reset",
        "actual_natural_process_exit_releases_original_os_lock_without_destructor",
        "actual_second_process_reports_state_locked_then_owner_drop_releases",
        "namespace_acl::tests::ancestor_parser_distinguishes_new_sibling_creation_from_existing_mutation",
        "namespace_acl::tests::exact_trustedinstaller_owner_and_maintenance_ace_are_namespace_only",
        "namespace_acl::tests::inherited_effective_mutator_is_not_treated_as_inherit_only",
        "namespace_acl::tests::missing_truncated_and_unbounded_acl_are_refused",
        "namespace_acl::tests::nearby_service_sids_never_gain_namespace_owner_or_mutator_trust",
        "namespace_acl::tests::trustedinstaller_owned_namespace_keeps_foreign_mutation_and_shape_refusals",
        "namespace_acl::tests::unknown_owner_and_ace_forms_do_not_grant_namespace_admission",
        "native_degraded_and_unqueryable_thread_tokens_never_fall_back",
        "native_directory_volume_observation_stays_bound_after_rename",
        "native_held_token_modification_is_refused",
        "native_local_ntfs_file_and_directory_report_same_volume",
        "native_nondisk_handle_is_rejected",
        "native_owner_lock_child",
        "native_same_effective_token_revalidates",
        "native_same_sid_replacement_is_refused_and_cannot_revive",
        "native_volume_observation_stays_bound_to_renamed_held_object",
        "parent_anchor::fresh_private_directory::private_owner_lock::original_store_file::tests::actual_original_io_keeps_marker_and_payload_bytes_across_cold_open",
        "parent_anchor::fresh_private_directory::private_owner_lock::owner_file::tests::actual_private_file_extent_error_refuses_later_writes_without_growth",
        "parent_anchor::fresh_private_directory::private_owner_lock::owner_file::tests::actual_private_journal_reopens_original_bytes_and_appends_under_same_lock",
        "parent_anchor::fresh_private_directory::private_owner_lock::owner_file::tests::actual_read_only_private_file_cannot_write_truncate_or_create_missing",
        "parent_anchor::fresh_private_directory::private_owner_lock::owner_read::tests::actual_locked_read_descriptor_change_is_not_absence_or_repairable",
        "parent_anchor::fresh_private_directory::private_owner_lock::owner_read::tests::actual_locked_read_keeps_ancestry_alive_and_missing_is_only_observation",
        "parent_anchor::fresh_private_directory::private_owner_lock::owner_read::tests::actual_locked_read_rejects_real_hardlink_without_adopting_it",
        "parent_anchor::fresh_private_directory::private_owner_lock::owner_read::tests::actual_locked_read_size_error_fences_later_larger_read_without_reset",
        "parent_anchor::fresh_private_directory::private_owner_lock::owner_stage::tests::actual_locked_stage_replaces_synced_original_without_path_reopen",
        "parent_anchor::fresh_private_directory::private_owner_lock::owner_stage::tests::actual_locked_stage_share_conflict_never_replaces_or_repairs_state",
        "parent_anchor::fresh_private_directory::private_owner_lock::tests::actual_marker_sharing_error_is_rejection_not_state_locked_and_stays_refused",
        "parent_anchor::fresh_private_directory::private_owner_lock::tests::actual_owner_lock_refuses_shared_context_poison_without_recovery",
        "parent_anchor::fresh_private_directory::tests::actual_cold_candidate_never_creates_missing_or_adopts_changed_dacl",
        "parent_anchor::fresh_private_directory::tests::actual_cold_candidate_preserves_existing_bytes_and_shared_identity",
        "parent_anchor::fresh_private_directory::tests::actual_directory_context_poison_never_recovers_into_success",
        "parent_anchor::fresh_private_directory::tests::actual_new_directory_has_exact_protected_owner_dacl_on_original_handle",
        "parent_anchor::fresh_private_directory::tests::actual_parent_flush_uses_held_id_after_former_path_is_replaced",
        "parent_anchor::fresh_private_directory::tests::actual_parent_write_sharing_conflict_is_not_retried_or_repaired",
        "parent_anchor::fresh_private_directory::tests::actual_private_root_allows_compatible_second_owner_open_before_lock",
        "parent_anchor::fresh_private_directory::tests::actual_writable_directory_syncs_new_entry_without_noop_or_fallback",
        "parent_anchor::fresh_private_directory::tests::changed_child_descriptor_cannot_be_repaired_into_same_fresh_role",
        "parent_anchor::fresh_private_directory::tests::create_only_collision_never_adopts_or_overwrites_existing_state",
        "parent_anchor::tests::actual_ancestor_chain_revalidates_and_reopens_without_touching_state",
        "parent_anchor::tests::actual_canonical_drive_prefix_preserves_held_ancestry_and_store_creation",
        "parent_anchor::tests::actual_parent_delete_child_rights_reject_live_and_cold_anchor",
        "primary_owner::tests::actual_elevated_primary_owner_remains_live",
        "primary_owner::tests::primary_owner_stays_refused_after_impersonation_is_restored",
        "primary_owner::tests::real_restricted_primary_token_is_refused",
        "primary_owner::tests::same_user_impersonation_cannot_mint_primary_owner",
        "security::tests::native_owner_only_readback_is_valid_for_file_and_directory",
        "security::tests::native_readback_parser_rejects_altered_forms_and_every_truncation",
        "security::tests::native_rejects_existing_unsafe_dacls_without_repair",
        "security::tests::native_rejects_wrong_expected_sid_and_unsafe_object_shapes",
        "security::tests::native_unqueryable_thread_token_never_falls_back_to_process_user",
    ]
)

FILE_IDENTITY_REQUIRED_TESTS = frozenset(
    [
        "file_identity_windows::tests::an_unavailable_identity_is_an_error_on_either_side",
        "file_identity_windows::tests::cloned_handle_preserves_identity",
        "file_identity_windows::tests::equal_contents_and_lengths_do_not_make_different_files_match",
        "file_identity_windows::tests::independently_opened_handles_to_one_file_match",
        "file_identity_windows::tests::retained_handle_distinguishes_a_same_size_path_replacement",
    ]
)

DURABLE_PUBLICATION_REQUIRED_TESTS = frozenset(
    [
        "durable_publish::tests::cross_directory_publish_rejects_without_changing_either_file",
        "durable_publish::tests::synchronized_file_is_created_then_replaced",
        "durable_publish::tests::windows_locked_destination_rejects_then_write_through_replacement_succeeds",
        "durable_publish::tests::windows_rejects_interior_nul_before_calling_the_os",
    ]
)

BAO_LEASE_REQUIRED_TESTS = frozenset(
    [
        "lease_lifecycle::tests::issue_unknown_reconciles_without_duplicate_issue",
        "lease_lifecycle::tests::reused_operation_id_with_changed_semantics_conflicts",
        "lease_lifecycle::tests::issue_rejects_non_active_provider_observations_without_durable_mutation",
        "lease_lifecycle::tests::renew_unknown_blocks_fabricated_success_until_reconciled",
        "lease_lifecycle::tests::revoke_unknown_stays_nonterminal_until_provider_observation",
        "lease_lifecycle::tests::provider_not_applied_restores_active_lease_after_unknown",
        "lease_lifecycle::tests::expiry_is_durable_and_terminal_for_renewal",
        "lease_lifecycle::indeterminate_tests::post_rename_failure_cannot_reactivate_a_revoked_lease_or_serve_stale_fast_paths",
        "lease_lifecycle::indeterminate_tests::pre_rename_failure_keeps_current_state_available_and_can_retry",
    ]
)


WAL_IDENTITY_REQUIRED_TESTS = frozenset(
    [
        "control_owner::control_wal::windows_identity_tests::same_size_replacement_is_rejected_before_any_append",
        "control_owner::control_wal::windows_identity_tests::unchanged_locked_writer_accepts_an_event_and_reopens",
    ]
)


def validate_junit(
    root: ET.Element,
    minimum_suites: dict[str, int] = MINIMUM_SUITE_TESTS,
    *,
    prefix: str | tuple[str, ...] = "",
    required_cases: frozenset[str] = frozenset(),
) -> dict[str, int]:
    """Require expected native targets, minimum counts, and no skipped or retried tests."""
    for outcome in ("failures", "errors", "skipped", "disabled"):
        if int(root.get(outcome, "0")) != 0:
            raise ValueError(f"native report totals contain {outcome}")
    suites = root.findall("testsuite")
    if Counter(suite.get("name") for suite in suites) != Counter(minimum_suites.keys()):
        raise ValueError("native suite set is missing, duplicated or unexpected")
    counts = {}
    observed_names = set()
    for suite in suites:
        name = suite.attrib["name"]
        cases = suite.findall("testcase")
        if len(cases) < minimum_suites[name]:
            raise ValueError(f"too few native tests in {name}: {len(cases)}")
        names = [case.get("name") for case in cases]
        if not all(names) or len(set(names)) != len(names):
            raise ValueError(f"missing or duplicate test names in {name}")
        if prefix and not all(case.startswith(prefix) for case in names):
            raise ValueError(f"unexpected selected test name in {name}")
        observed_names.update(names)
        if int(suite.get("tests", "-1")) != len(cases):
            raise ValueError(f"inconsistent test count in {name}")
        for outcome in ("failures", "errors", "skipped", "disabled"):
            if int(suite.get(outcome, "0")) != 0:
                raise ValueError(f"{name} reports {outcome}")
        for tag in (
            "failure",
            "error",
            "skipped",
            "flakyFailure",
            "flakyError",
            "rerunFailure",
            "rerunError",
        ):
            if suite.findall(f".//{tag}"):
                raise ValueError(f"{name} contains {tag} results")
        counts[name] = len(cases)
    if int(root.get("tests", "-1")) != sum(counts.values()):
        raise ValueError("inconsistent total native test count")
    if not required_cases.issubset(observed_names):
        raise ValueError(
            f"missing required native cases: {sorted(required_cases - observed_names)}"
        )
    return counts


def native_environment() -> dict:
    if sys.platform != "win32":
        raise RuntimeError("this gate requires native Windows execution")
    command = r"""
    $ErrorActionPreference = 'Stop'
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Native private-state tests require an elevated administrator'
    }
    if ($identity.ImpersonationLevel -ne [Security.Principal.TokenImpersonationLevel]::None) {
        throw 'Native private-state tests require the actual primary context'
    }
    if ($env:SystemDrive -notmatch '^[A-Za-z]:$') { throw 'Invalid SystemDrive' }
    $drive = [IO.DriveInfo]::new($env:SystemDrive + '\')
    if ($drive.DriveType -ne [IO.DriveType]::Fixed -or $drive.DriveFormat -ne 'NTFS') {
        throw 'Native private-state fixtures require a local fixed NTFS system drive'
    }
    @{ platform = 'Windows'; administrator = $true; primary_context = $true;
       architecture = [Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString();
       system_drive = $drive.Name; filesystem = $drive.DriveFormat } | ConvertTo-Json -Compress
    """
    output = subprocess.check_output(
        ["pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command],
        text=True,
    )
    return json.loads(output)


def validate_native_target(target: str, environment: dict, compiler: str) -> None:
    if (
        target not in NATIVE_TARGETS
        or environment["architecture"] != NATIVE_TARGETS[target]
    ):
        raise RuntimeError(
            "the requested test target must match the actual Windows OS architecture"
        )
    fields = dict(line.split(": ", 1) for line in compiler.splitlines() if ": " in line)
    if fields.get("release") != "1.96.0" or fields.get("host") not in NATIVE_TARGETS:
        raise RuntimeError(
            "native qualification requires the pinned Windows Rust 1.96.0 compiler"
        )


def validate_tls_source(workspace: dict, lock: dict) -> None:
    selection = workspace.get("patch", {}).get("crates-io", {}).get("native-tls", {})
    if selection != {"path": TLS_SOURCE_PATH}:
        raise RuntimeError("the reviewed native-tls path override must be present")
    packages = [entry for entry in lock["package"] if entry["name"] == "native-tls"]
    if (
        len(packages) != 1
        or packages[0]["version"] != "0.2.14"
        or "source" in packages[0]
    ):
        raise RuntimeError(
            "Cargo.lock must select the reviewed local native-tls 0.2.14 source"
        )


def junit_report_path(workspace: Path, config: dict) -> Path:
    # Nextest's store is workspace-relative and independent of CARGO_TARGET_DIR.
    store = config.get("store", {}).get("dir", "target/nextest")
    report = config.get("profile", {}).get("local", {}).get("junit", {}).get("path")
    if store != "target/nextest" or report != "junit.xml":
        raise RuntimeError(
            "update the native gate for the changed nextest report configuration"
        )
    return workspace / "target/nextest/local/junit.xml"


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    artifacts = Path(
        tempfile.mkdtemp(prefix="hepta-native-evidence-", dir=os.environ["RUNNER_TEMP"])
    )
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write(f"artifacts={artifacts}\n")
    report = {"native_host": False, "qualified": False, "checks": {}}
    try:
        environment = native_environment()
        report["environment"] = environment
        target = os.environ["HEPTA_NATIVE_WINDOWS_TARGET"]
        compiler = subprocess.check_output(
            ["rustc", "-Vv"], cwd=repo / "codex-rs", text=True
        )
        validate_native_target(target, environment, compiler)
        report.update(native_host=True, compiler=compiler, target=target)
        expected = os.environ["EXPECTED_SHA"]
        if not re.fullmatch(r"[0-9a-f]{40}", expected):
            raise ValueError("EXPECTED_SHA must be an exact commit")
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()
        report["head"] = head
        if head != expected:
            raise ValueError("native test checkout does not match EXPECTED_SHA")
        subprocess.run(
            ["git", "diff", "--exit-code", "HEAD", "--"], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "diff", "--cached", "--exit-code", "HEAD", "--"],
            cwd=repo,
            check=True,
        )
        report["tree"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True
        ).strip()
        report["source_trees"] = {}
        for source in (
            "utils/windows-private-state",
            "utils/path-utils",
            "hepta-cell-roles",
            "hepta-bao-adapter",
            TLS_SOURCE_PATH,
        ):
            report["source_trees"][source] = subprocess.check_output(
                ["git", "rev-parse", f"HEAD:codex-rs/{source}"], cwd=repo, text=True
            ).strip()
        lock_bytes = (repo / "codex-rs/Cargo.lock").read_bytes()
        report["cargo_lock_sha256"] = hashlib.sha256(lock_bytes).hexdigest()
        validate_tls_source(
            tomllib.loads((repo / "codex-rs/Cargo.toml").read_text(encoding="utf-8")),
            tomllib.loads(lock_bytes.decode("utf-8")),
        )
        junit = junit_report_path(
            repo / "codex-rs",
            tomllib.loads(
                (repo / "codex-rs/.config/nextest.toml").read_text(encoding="utf-8")
            ),
        )
        if junit.exists():
            shutil.copyfile(junit, artifacts / "preceding-scope-wal-junit.xml")
        checks = (
            (
                "private-state",
                ["-p", PACKAGE],
                MINIMUM_SUITE_TESTS,
                "",
                PRIVATE_STATE_REQUIRED_TESTS,
            ),
            (
                "file-identity",
                ["--lib", "-p", "codex-utils-path", "file_identity_windows::tests::"],
                {"codex-utils-path": 5},
                "file_identity_windows::tests::",
                FILE_IDENTITY_REQUIRED_TESTS,
            ),
            (
                "durable-publication",
                ["--lib", "-p", "codex-utils-path", "durable_publish::tests::"],
                {"codex-utils-path": len(DURABLE_PUBLICATION_REQUIRED_TESTS)},
                "durable_publish::tests::",
                DURABLE_PUBLICATION_REQUIRED_TESTS,
            ),
            (
                "bao-lease-lifecycle",
                ["--lib", "-p", "codex-hepta-bao-adapter", "lease_lifecycle::"],
                {"codex-hepta-bao-adapter": len(BAO_LEASE_REQUIRED_TESTS)},
                ("lease_lifecycle::tests::", "lease_lifecycle::indeterminate_tests::"),
                BAO_LEASE_REQUIRED_TESTS,
            ),
            (
                "wal-identity",
                [
                    "--lib",
                    "-p",
                    "codex-hepta-cell-roles",
                    "control_owner::control_wal::windows_identity_tests::",
                ],
                {"codex-hepta-cell-roles": 2},
                "control_owner::control_wal::windows_identity_tests::",
                WAL_IDENTITY_REQUIRED_TESTS,
            ),
            (
                "tls",
                ["--lib", "-p", "codex-http-client", "-E", TLS_FILTER],
                {"codex-http-client": len(TLS_REQUIRED_TESTS)},
                (
                    "tls_backend_fallback::tests::",
                    "route_aware_client_pool::tls_fallback_tests::",
                ),
                TLS_REQUIRED_TESTS,
            ),
        )
        with tempfile.TemporaryDirectory(
            prefix="hepta-native-ci-", dir=environment["system_drive"]
        ) as temporary:
            report["temporary_directory"] = temporary
            env = dict(os.environ, TEMP=temporary, TMP=temporary)
            for label, selection, minimums, prefix, required in checks:
                junit.unlink(missing_ok=True)
                command = [
                    "just",
                    "test",
                    "--locked",
                    "--target",
                    target,
                    *selection,
                    "--test-threads",
                    "1",
                    "--retries",
                    "0",
                    "--no-tests",
                    "fail",
                ]
                check = {
                    "command": command,
                    "qualified": False,
                    "required_test_names": sorted(required),
                }
                report["checks"][label] = check
                result = subprocess.run(
                    command, cwd=repo / "codex-rs", env=env, check=False
                )
                check["exit_code"] = result.returncode
                if junit.exists():
                    shutil.copyfile(junit, artifacts / f"{label}-junit.xml")
                if result.returncode:
                    raise RuntimeError(
                        f"native {label} tests exited {result.returncode}"
                    )
                check["tests_by_suite"] = validate_junit(
                    ET.parse(junit).getroot(),
                    minimums,
                    prefix=prefix,
                    required_cases=required,
                )
                check["qualified"] = True
        report["executed_test_total"] = sum(
            sum(check["tests_by_suite"].values()) for check in report["checks"].values()
        )
        report["qualified"] = True
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        if "temporary_directory" in report:
            report["temporary_directory_removed"] = not Path(
                report["temporary_directory"]
            ).exists()
        (artifacts / "qualification.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
