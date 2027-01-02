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
complete worker-host and Memory packages. It first builds the actual source CLI
and process-issuer fixture binary, records their byte hashes, and supplies the
source-built CLI to the real Agentd/HTTP-SSE integration fixture. The new plain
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

Corrected-source format preparation is complete. Its original package tests,
physical Replay execution and Clippy are **not yet observed**. A draft branch
and this protocol do not make the source ready for integration.
