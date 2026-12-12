# Native observation to explicit owner Replay

## Source and scope

The product source is commit `9a80492efa038559d6817d8f428cb0039046f550`.
It descends from the exact integration of native Cell source
`343cbf11238db2a320bbbe7f34df92bd3614bf98` and native observed-turn source
`88b0cfd71964f40e41a143bde6902008782036e3`, followed by the Memory bridge and
its physical fixture extension. This qualification stage changes only runner
files and explicit local-profile JUnit output configuration.

The bridge accepts the private live-capture capability, one plain-text request,
and explicitly disabled request environments. It refuses additional context,
attachments, text elements, inherited request environments and request overrides.
The full serialized Memory document has a 64 KiB bound checked before append.
It preserves every current capture binding field and the actual request,
typed terminal, and settled output bytes.

An explicit source-owner save creates private Memory. It creates no sharing
grant. An existing Replay grant must match the exact Memory revision, consumer
workspace, consumer identity and dense Cell scope. Each observation read checks
the current owner-backed grant and Memory again. Recall, copied equal JSON under
another Memory identity, stale policy revisions, revocation and source tombstones
cannot substitute for that current use.

This is an in-process trusted-owner API. It does not collect real user consent,
create a remote owner identity, certify provider correctness, assert complete
provider/system context, create semantic features, mint independent outcome
labels, train a Cell, adopt an artifact or issue rewards. Memory persists; its
private Stored/Replay capabilities remain process-local and cannot be rehydrated
after restart. Previously returned bytes or Arc clones cannot be erased by
revocation. Later use boundaries must revalidate again.

## Actual dependency preparation

The original hosted lock preparation ran at commit
`2dbe08f7de7ea9e03f64d5b559f5a97475c9455f`, run `46589967711`,
job `142445113017`, artifact `15458499071`. Original
`just bazel-lock-update`, `just bazel-lock-check` and `git diff --check`
all exited 0. The generated lock is byte-identical to the prior lock:
Git blob `14aa1e84d3f064cbfbec69b528b725740fe21b8c`,
SHA-256 `e266be1d437792d5713608df41f10d2fa8e58ba5f85681c00cf0a097222e432c`.

Independent readback verified all 246 archive manifest entries, all 231 original
source inputs against that exact Git commit, and 228 dependency inputs against
the formal bridge source. No fabricated lock difference was introduced. The
existing Bazel crate macro derives normal/dev dependencies from Cargo metadata
and already includes `src/**/*.rs`; this change adds no compile-time file reads.
The three earlier local environment failures remain retained evidence.

## Qualification procedure

The runner uses the complete original five Cell/runtime packages and adds the
complete worker-host and Memory packages. It builds the actual source CLI
and process-issuer fixture binary and preserves those initial byte hashes. It
then compiles the exact seven-package test target set through nextest's
binaries-only list, freezes the actual CLI and nextest-mapped issuer bytes before
native tests, and supplies that source-built CLI to the real Agentd/HTTP-SSE
integration fixture. The new plain
turn is the fifth independent authority-fixture claim, after all original
context-withdrawal, correction, full-cache and journal assertions. Fixture
responses and fixture-owner authorization are controlled test data.

The command is `just test --locked` with seven package selectors, two test
threads, zero retries and no test-name filters. Existing per-test deadlines and
ignored tests remain unchanged. The five required capture/Replay/physical
cases must each appear once and pass in a fresh JUnit report; the whole original
package command must succeed. JUnit is read from the local profile's workspace
store, independently of `CARGO_TARGET_DIR`. Only the report output section is
added; no scheduling, retry, filter or timeout setting changes.

After successful package tests, the runner executes scoped `just fix`, then
`just fmt`, then a whitespace/source readback. It runs no tests after fix or
format. Any post-tool source mutation fails the qualification and is preserved.
Original full logs, failures, source identities, JUnit, binaries' identities and
temporary-root cleanup state are retained even when a gate fails.

The temporary helper is exactly the reviewed owned-root implementation from
`ab037520e7eec04f6fbb6e457dcd866f832194a4`, with all eight original controls.
This is an explicit short canonical private TMP qualification on Ubuntu and
macOS, not evidence for default long-path behavior. The 90-minute workflow
budget includes source CLI construction and seven full packages; the existing
45-minute command watchdog and original per-test deadlines are retained.

Reported command wall and waited-child CPU are engineering observations. They
exclude checkout/tool setup, do not measure every persistent daemon, and are
not proof of paid useful work, model learning, throughput, or speedup. No final
panel, new teacher data, model selection, or adoption is performed here.

## Actual first failure and corrected source

The original qualification at `6d8c722489c7fd3ba2464c7dbe097f7a9434fa75`,
run `46592632042`, failed on both Ubuntu (`142453959425`) and macOS
(`142453959177`). Both source CLI/issuer builds completed successfully. The
complete seven-package command then failed during test compilation with three
`E0599` errors: the new unit and physical fixtures called `HeptaFleetRoot.agent`,
but the actual API is `HeptaFleetRoot.layout().agent`. No nextest cases ran,
no JUnit test result was produced, and no physical Replay pass is claimed.
Both original temporary-root control suites passed, and both owned roots cleaned.

The original artifacts remain identified as Ubuntu `15461417042`, 109,893 bytes,
SHA-256 `1a5a9c85ba763855e6e2f747cdafe067a0dab5bb772d1f2f67914920cab8d209`,
and macOS `15460899388`, 107,450 bytes,
SHA-256 `2e4cdba8c08262a4b038a42aa05fba4399affe3d734247d16b711e9e9b2188e0`.
Independent readback checked all 20 manifest entries and 501 actual Git source
hashes in each original archive; source remained unchanged. These are retained
compile-stage failures, not successful native qualifications.

Source correction `0bcb7f6da842d7a1e7f38c9214b7bba14e93b13a` repairs the two
unit calls in the source stage. Product `9a80492efa038559d6817d8f428cb0039046f550`
integrates that correction and repairs the physical call. Only the three path
construction calls changed; production behavior, assertions, dependencies,
thresholds, package scope and time budgets are unchanged. The runner and source
pins now name this new exact product epoch. There is no retry of the old head.

At qualifier 904e9608d4c950d512d8b38f11b49cc1380a9150, original run
46597540897 completed native tests on both platforms: Ubuntu 1202 passed / 13
skipped, macOS 1200 passed / 13 skipped, with all five required cases passing.
The physical case took 0.997 seconds and 2.951 seconds respectively. Scoped
fix/fmt and source checks succeeded. Both complete qualifications still failed
the final fixture-binary identity gate. The old runner did not record the
mismatching name or intermediate phase, so those historical facts remain absent.

Original Ubuntu artifact 15463670647 is 229911 bytes, SHA-256
12067c4d0efbed5e34e2fc40ce229e0a8d221fe8074cd0e32d5308ef5a3474e4.
Original macOS artifact 15464457560 is 229824 bytes, SHA-256
bc03ee0beb99476371334f9e4846c62f5f0dcfefb11da9404b34ef7337477507.
Both original ZIPs, all 28 manifest entries, 501 selected Git source files and
15 individual file pins were independently read before local executor loss.
The document's product_source header still named e978f1f while the runner and
all actual fixed-file pins named the new product. This metadata omission is
retained as a finding; the new epoch repairs it and requires header equality.

## Measured build-phase cause and new native freeze

Independent build-only source f0686548475a3c74252551522c5fe5aaab1f840c, run
46601937482 / job 142485095665, compiled the unchanged 904e9608 subject without
executing any test harness or model. Original artifact 15464829416 is 1155433
bytes, SHA-256
6b6dc8d7410fcac1201fda291a048a7d9b7a334a453a452ef6767ea8a23cb52a.
Independent artifact observer ea49074f28b4e8daaaba6b980d2eba2621738205, run
46609257525 / job 142509950658, verified all 49 members, 48 manifest entries,
nine retained files against actual Git bytes, and all four retained issuer
executables. The observer only read the original artifact.

Only test_final_use_issuer changed between initial fixture build and the same
seven-package test-target compilation: its 510480-byte SHA-256 changed from
5d690fd11b800d1d4eaca8b905b49c00590e9be088156a7f26ea095185939f96 to
54b6b8ff16350c041ff59c821a6270ab11cc49b0c2ead93cee4c774ffa32f4f1.
It stayed unchanged after scoped fix and fmt. The 560146344-byte CLI stayed
ab8c9eb45f614710ae46b79c1d8b506aa8d73fd8bb3a7beb5bb05881ab426742
through all four phases. These measured phases do not retroactively replace
missing observations in the older failed native run.

The new runner preserves initial identities, performs the same binaries-only
compilation before freezing, and binds the issuer through actual nextest
non-test-binary metadata and the actual Cargo package ID. The compile environment
matches the original just test wrapper; each override is recorded and restored.
It retains the frozen small issuer's actual bytes, streams binary hashing, and
records and checks both executable identities after native tests, scoped fix
and final fmt. A mismatch names its phase and executable and remains a failure.
No identity gate, test assertion, scope, timeout or retry is removed.

The original full just test command still runs once, followed by fix then fmt
and no subsequent tests. In addition to the original required-case and package
checks, this unchanged product epoch requires exactly 1202 passes on Linux or
1200 on macOS and the original 13 skips. The source record now includes and pins
the actual .cargo/config.toml; SOURCE_PINS.product_source must equal PRODUCT.

The local executor is unavailable. This new source preparation has not been
formatted or executed locally; the original hosted preflight and full native
qualification remain required. The ROG artifact-read operation under key
native-replay-build-artifact-read-46601937482-fadf-v1 remains UNKNOWN and is not
restarted or settled by either artifact observer or this native qualification.
