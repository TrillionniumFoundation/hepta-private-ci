# Combined native Cell qualification: exact source and retained failures

This record preserves the original package-selection error, both local bootstrap attempts, the corrected source's local quota failure, its successful independent Linux qualification and its failed original ARM qualification. It accompanies the main-preserving candidate in PR #7751. These are separate source/execution epochs; a later pass does not replace an earlier failure or retroactively qualify a different package selection.

## Corrected source and actual Linux result

- Tested commit: **343cbf11238db2a320bbbe7f34df92bd3614bf98**
- Tested tree: **ee7c94f5d564500bc80d6a2b6941c6611fbc2a13**
- Main ancestry retained by the integration: **b738c187016371a60165fdf82ca2a57112f5082a**
- Workflow: [46558536077](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46558536077)
- Ubuntu 24.04 job: **142344285811**, conclusion **success**
- Actual native tests: **814 passed, 6 skipped**, 31 test binaries, **76.410 seconds**
- No retries; two test threads. No test-specific deadlines or assertions changed.

| Original workspace package | Actual passed methods |
| --- | ---: |
| codex-hepta-agentd | 274 |
| codex-hepta-neuron | 244 |
| codex-http-client | 93 |
| codex-skills-extension | 175 |
| codex-utils-pty | 28 |
| Total | 814 |

These counts were checked against every actual PASS line, including the package's integration-binary suffixes. The original nextest log reports six skipped tests but does not print their names. Four preexisting ignored methods have separately been identified in the Agentd source: the local-provider opt-in smoke, the explicit external-provider opt-in smoke, optional_module_process_entrypoint and durable_owner_history_and_concurrent_training_profile. The subprocess entrypoint is invoked explicitly by its parent regression. This record does not invent the identities of the other two skipped entries or claim all optional live-provider profiles executed.

The changed skills fixture belongs to **codex-rs/ext/skills**, package **codex-skills-extension**. This corrected gate actually selects that package. The earlier codex-skills run below did not cover it.

### Commands and post-tool source

```text
just test --locked -p codex-hepta-neuron -p codex-hepta-agentd -p codex-skills-extension -p codex-utils-pty -p codex-http-client --test-threads 2 --retries 0
just fix -p codex-hepta-neuron -p codex-hepta-agentd -p codex-skills-extension -p codex-utils-pty -p codex-http-client
just fmt --base b738c187016371a60165fdf82ca2a57112f5082a
git diff --check
```

All four commands exited 0. Build plus test took **642.241428282 seconds**, with **1296.840964 child CPU seconds**. Scoped fix took **232.949090987 seconds**, final formatting **2.218010822 seconds**, and the complete wrapper **877.996889725 seconds**. These are observed host/process costs, not billable ownership evidence or a speed comparison.

The actual TOOLING_SOURCE.json reports **source_unchanged = true**, changed_paths = [], and no tests after fix/fmt. Both FINAL_DIFF.patch and INDEX_DIFF.patch are empty. Thus the published 343 source is also the unchanged post-tool source; no untested formatter change is hidden.

The source composition's original six heads, normal merge ancestry, full selected-package file hashes and exact commands are retained inside SOURCE.json. Passing this combination does not qualify a full workspace/Bazel run, a newly added capture stage, deployment, production adoption or model quality.

## macOS ARM

The same source `343cbf11238db2a320bbbe7f34df92bd3614bf98` ran on macOS 15 ARM job **142344286318** and **failed**: **777 passed, 37 failed, 1 timed out, 6 skipped**. All 815 executed methods were reported in **79.830 seconds**. Build plus test took **1061.038933875 seconds**, **1917.452377 child CPU seconds**, and returned 100. Fix/fmt were not reached. The original finally record retained the RuntimeError, no preservation errors, no changed paths and empty patches.

Actual passed-method counts are Agentd 236, Neuron 242, HTTP client 95, skills-extension 175 and PTY 29. Platform-specific methods explain why the attempted ARM total differs from Linux; this record does not compare different test totals as a performance result.

The complete 260525-byte original test log was read, and each of the 38 failed/timed-out blocks was independently indexed in `ARM_FAILURES.json`:

| Original failure category | Cases | Evidence |
| --- | ---: | --- |
| Unix socket path exceeds the platform limit | 22 | `path must be shorter than SUN_LEN`; actual canonical temp root begins `/private/var/folders/...` |
| Cognitive fixture passes a noncanonical root | 10 | Existing gate rejects `per-agent cognitive root must be canonical and must not traverse a symlink` |
| AuthBus checkpoint parent is noncanonical | 2 | Existing gate rejects canonical/symlink-free parent |
| Recovery frontier is noncanonical | 2 | Existing recovery-file invariant rejects fixture |
| Native runtime integration | 1 | Wiremock expected one request and observed zero; original early error can be masked by Drop verification, and underlying cause is not yet established |
| Supervisord integration | 1 | Original 60.009-second timeout; no diagnostic stderr in the retained nextest block; underlying cause is not yet established |

These are actual failures, not reclassified as flaky successes. The socket and canonical-path gates are unchanged. A subsequent short, owner-private, canonical temporary-root qualification will be a new explicitly identified execution; this archive does not claim it has passed.

[CORRECTED_ARM_FAILURE.tar.xz](CORRECTED_ARM_FAILURE.tar.xz) contains the original Actions ZIP, complete decoded workflow log, complete test log, original reader, readback records and all indexed failure blocks. All seven bundle members and the original ZIP's eight manifest entries were verified.

- Bundle: **123816 bytes**, SHA256 **f0bd278ca3eadbfa81226e7eb10e0d0102df7c1b348beb0aeba8c6ede9adf0cc**
- Bundle Git blob: **61d57f3af104af0766231d6b33c82f3d3f31dced**
- Original artifact: **15447238319**, **68479 bytes**, SHA256 **a78c1b1464c2c48c12ecf7828caae42ee0e5a1b7aaab009bba01135d418f93a5**
- Full test log: **260525 bytes**, SHA256 **85e82ad12eae11dbf55459b08e6c34b983e9a73e9e88c0d6a1ef1449108be864**
- Complete decoded workflow log: **71027 UTF-8 bytes**, SHA256 **37434de0bbf49850f4fabc6ad996023c43ab5c36304341ca908cc21beca39363**

The remote reader's original launch and exact-key reconciliation both returned MCP timeout without a job ID, so that reader remains UNKNOWN, not failed or successful. A first local attempt received HTTP 403 from an expired download URL; a freshly issued original-artifact URL was then read and fully verified locally. These are evidence-retrieval events, not new Rust test executions.

## Earlier package-selection error and local attempts

[HEPTA_COMBINED_INITIAL_RESULTS.zip](HEPTA_COMBINED_INITIAL_RESULTS.zip) is the original, unchanged 25-member archive. Its 24 manifest entries were independently read and verified before publication.

- Bytes: **227372**
- SHA256: **6ca572052e25cda2e1c1b736d502b5b6795690807f50ad22fc412bdf2c4392c9**
- Git blob: **addb33434b6d3473bf159b444acc93c845b2ce47**

The older source **9fecc1e6185534c283fba5dc2e1bdc097132eb38** actually passed **690 tests, 6 skipped** on Linux, with these counts: Agentd 274, Neuron 244, HTTP client 93, codex-skills 51 and PTY 28. Its selected skills package was wrong for the changed fixture. Those 690 results are retained as true results for their actual selection, not described as the corrected five-package gate.

That run's fix generated two real Agentd source changes: removal of unused clones in cell_split_owner_tests.rs and collapsing a nested if-let in cognitive_context.rs. Their complete output and binary patch are retained. Root incorporated those reviewed changes into corrected 343, which was tested separately.

The same original archive preserves:

- Local accepted job **1a22f45315f-4d5a-2e3**: compilation failed because libclang 21 could not locate the installed standard stddef.h; no tests executed.
- Corrected-header job **1a22f49577b-4d5a-2f9**: runtime status reported cancellation with exit -15 and timed_out = false. No cancellation reason or completed execution receipt was reported. This is not labeled as a timeout or successful test run.
- Original workflow ZIP, complete decoded Linux workflow log, source manifests, raw local logs and process state records.

## Corrected source's independent local quota failure

[CORRECTED_343_LOCAL_FAILURE.tar.xz](CORRECTED_343_LOCAL_FAILURE.tar.xz) preserves all finally evidence and preparation logs from the separate AI395 directory for source 343.

- Bytes: **26172**
- SHA256: **a76d5599fb882e953d57cc1e4bd6e7d0ffaecc446e48da74295d278e723ccf4a**
- Git blob: **526dacd443fbec947432e93bffc21327f4c6d488**
- Members: 16 original regular evidence files plus EXPORT_MANIFEST.json
- Inner original-package command exit: **101**, disk quota error 122 during compilation
- Build attempt: **157.280096929 seconds**, **305.971509 child CPU seconds**
- Wrapper status: incomplete; original RuntimeError retained; preservation_errors = []
- Tests, fix and fmt: **not reached**

The archive excludes the full source checkout and the shared prior build target. It includes the original PREPARATION.json, full failed compiler log, exact source hashes, EXECUTION.json, changed-path record, empty source/index patches and original manifest. The prior target was only a build cache; this was not a cold-compile timing.

Accepted export job **1a22f7edba4-4d5a-3ee** verified the unchanged initial ZIP and retained the corrected failure without touching either execution tree.

## Successful Linux raw evidence

[CORRECTED_LINUX_GATE.tar.xz](CORRECTED_LINUX_GATE.tar.xz) retains the original downloaded Actions ZIP, complete decoded job log, original/corrected readback records and readback code. Accepted download job **1a22f7f39c7-4d5a-3f0** verified all 14 manifest entries of the 15-member ZIP; accepted bundle job **1a22f83c348-4d5a-402** produced this archive.

- Bundle bytes: **120868**
- Bundle SHA256: **6c9f84a8d6b5b6cea9bb4729e99572e488541ad6c006f5239e222f633da57e4e**
- Bundle Git blob: **663e9b9a74ddf85891bae6884a1b4e330254979a**
- Original artifact: **15445758550**, 83130 bytes
- Original artifact SHA256: **7f152e0b8d406892abb474ff21a128cd29e653ebe9c4bae22937adad9ac77be8**
- Complete decoded workflow log: **94398 UTF-8 bytes**
- Workflow log SHA256: **58472c78d9ebc3552a7bdf6bb1c3e5c7173c9895eb2e3164e2167f72439041e7**

The first readback parser incorrectly captured nextest's progress counter as a package name. Its receipt remains present. The second guarded parser omitted names with integration-binary suffixes and failed its exact-total assertion; its error and code remain present. The final parser, **COUNT_VERIFIED.py**, requires exactly one of the five package names for every one of the 814 actual PASS lines and verifies the total. These are analysis-tool corrections, not new executions or changes to the original successful tests. Use **LINUX_READBACK_v3.json** for verified package counts.
