# Standalone nextest scope amendment

This is a prospective execution amendment with zero control/model calls.
It changes no Rust/Python control, numerical budget or old V1 evidence.
The first PROTOCOL.json and its proposed config-file argument remain in
0a7f4d67ec083873f20e437adf45dc11d5d2f5ca.

The workspace is codex-hcsn-event-bridge. The three Hepta path dependencies
retain actual codex-rs workspace inheritance; they do not make the bridge a
member of the complete codex-rs workspace.

## Exact compatibility finding

Installed nextest is 0.9.146. Its tag cargo-nextest-0.9.146 has
nextest-filtering/src/compile.rs, Git blob
18ef4d71e2e9d3b791487f9bf1c334500e8fbd57: package filters call
expect_non_empty_packages and an empty match emits NoPackageMatch.
nextest-runner/src/config/overrides/imp.rs, Git blob
cd947b999628037c1ef79996fbcb07c7fcfe3db0, propagates those override errors as
ConfigParseErrorKind::CompileErrors. The two complete actual source files
and their source URLs are retained in the preparation evidence. This is a
source inspection, not a test execution or a claim of full nextest review.

Passing the full codex-rs config to this standalone graph would be refused;
unrelated package filters are not simply ignored by the parser. The original
config is fixed at 6f9c1d5adba582098378573a56cee66a112c15ec, path
codex-rs/.config/nextest.toml, Git blob
b4d157a15341bce7a32d6a1eb7003787d3ede138. There are 13 default overrides and
one local override, 14 total. The earlier informal count of 13 covered only
the default list; both lists are enumerated below.

## Complete selected identity and override analysis

Package codex-hcsn-event-bridge; binary qualify-event-bridge; kind bin;
Unix host. The collector requires exactly these four full test names:

- bounded_file::tests::r01_exact_limit_file_is_accepted
- bounded_file::tests::r02_growth_after_open_is_limited_to_one_sentinel
- bounded_file::tests::r03_replacement_keeps_old_descriptor_then_rejects_path_identity
- bounded_file::tests::r04_last_component_symlink_is_not_followed

| Section/index | Full original filter expression | Platform | Why no selected match |
| --- | --- | --- | --- |
| default 0 | `test(rmcp_client) \| test(humanlike_typing_1000_chars_appears_live_no_placeholder)` | any | neither test substring is present |
| default 1 | `test(approval_matrix_covers_all_modes)` | any | test substring is absent |
| default 2 | `package(codex-app-server-protocol) & (test(typescript_schema_fixtures_match_generated) \| test(json_schema_fixtures_match_generated) \| test(generate_ts_with_experimental_api_retains_experimental_entries) \| test(generated_ts_optional_nullable_fields_only_in_params) \| test(generate_json_filters_experimental_fields_and_methods))` | any | different package |
| default 3 | `package(codex-app-server) & kind(test)` | any | different package and bin kind |
| local 0 | `package(codex-app-server) & kind(test)` | any | different package and bin kind |
| default 4 | `package(codex-core) & kind(test) & test(apply_patch_cli)` | any | different package |
| default 5 | `package(codex-windows-sandbox) & test(legacy_)` | any | different package |
| default 6 | `test(start_thread_uses_all_default_environments_from_codex_home)` | `cfg(windows)` | Unix host and test substring absent |
| default 7 | `test(suite::resume::) \| test(suite::cli_stream::) \| test(suite::auth_env::) \| test(start_thread_uses_all_default_environments_from_codex_home) \| test(connect_stdio_command_initializes_json_rpc_client_on_windows)` | `cfg(windows)` | Unix host and every test substring absent |
| default 8 | `package(codex-hepta-learning-ledger) & test(history_exceeds_v1_record_capacity_without_resetting_chain_or_limits)` | any | different package |
| default 9 | `package(codex-hepta-learning-ledger) & test(signed_product_history_curve_append_lookup_reopen_and_exact_retry)` | any | different package |
| default 10 | `package(codex-hepta-operations) & test(growing_history_keeps_early_identity_and_domain_count_after_restart)` | any | different package |
| default 11 | `package(codex-hepta-supervisor) & test(qualifies_256_instances_fault_waves_and_global_lock_hol)` | any | different package |
| default 12 | `package(codex-hepta-supervisor) & binary(paired_process_product)` | any | different package and binary |

No other selected test is permitted, and no qualifier main or old 45-case
qualification is called. Every listed package mismatch is false for the
fixed selected package, independently of other operands. All test-only
selectors also fail for the four exact names. Thus no original override
changes the settings of these controls.

## Preserved effective policy

nextest-standalone.toml copies the original default/local profiles and both
JUnit sections without changing values:

| Field | Original | Standalone |
| --- | --- | --- |
| profile.default.retries | 1 | 1 |
| profile.default.slow-timeout.period | 30s | 30s |
| profile.default.slow-timeout.terminate-after | 2 | 2 |
| profile.default.junit.path | junit.xml | junit.xml |
| profile.local.inherits | default | default |
| profile.local.junit.path | junit.xml | junit.xml |

Other effective settings retain the same installed nextest defaults.
No test group is assigned by an applicable override. The existing command
still explicitly selects one test thread. This is only a projection for
the exact package/binary/platform/four-name set above, not permission to
apply it to unrelated tests.

The stock just test entry remains unchanged. The prospective config-file
argument is replaced with hardening_v2/nextest-standalone.toml. No retry or
test watchdog is disabled. A retry, failed first attempt, skipped/missing
selected case or unknown attempt rejects first-attempt qualification.
All stock attempts and complete costs are retained. Administrative timers
do not terminate Cargo compilation; the unchanged test watchdog is a separate
nextest policy.

The required just bazel-lock-update remains a separately recorded command.
Its two crate.from_cargo declarations do not include this standalone manifest;
Bazel success is not standalone lock validation. Actual locked Cargo/nextest
metadata and compilation must establish that distinct result.

Before execution, the freeze must bind actual manifests and inherited
configs, both locks, complete source union, exact tools and the actual nextest
store/JUnit location. This amendment supplies no production authority, source
lease, utility or reward.
