# Controlled live Worker and separate owner native qualification, epoch 2

## Frozen product and prior failure

Freeze product `66f5a6f035308c2538fd99fe583629ce8c97aaba`.
The first qualifier `8378004dc472a8c556829104a23696b08856920d`
(run 46708422809) failed on Linux and Intel while building fixture binaries:
the new protocol used `serde_json::Value` but declared serde_json only as
a dev dependency. No native test ran. Its ARM job was cancelled before any
step, with cause UNKNOWN. All original failures remain separate and unchanged.

The narrow product repair `514b657f3cdf0e02632952c194e184a075678982`
makes the existing workspace dependency available to production code.
The composed fixture adds the real Worker path and its Bazel runtime inputs.
Actual lock qualification `eae8ee4a27bdfeafd2bec3c7417c35c46e44e033`
(run 46717477827, job 142893433558) completed all nine commands successfully.
The complete original 829133-byte archive was read back: 289 members,
288 manifest entries and 256 selected raw Git sources matched.
The original and actually generated MODULE.bazel.lock are byte-identical.
The product format check and all three exact target queries passed; no native
package, privileged fixture, or model test ran in that lock qualification.

## Complete original package scope

Run the original `just test` path on all seven complete packages: Neuron,
Agentd, Skills, PTY, HTTP client, Worker host, and Memory. There is no
test-name filter on the complete run. Every active identity in the actual
full nextest inventory must appear exactly once as passed in original JUnit.
Retain the exact 13 original ignored identities and five explicit ignored
fixture identities. All 31 required cases must be active and pass.
These counts do not substitute for the complete run.

The original 13 identities retain their SOURCE_DERIVED_DEFAULT_UNIX provenance
and its limitation in INPUTS.json. They are checked against the new full
runtime case inventory. An ignored child may be invoked by a parent;
an ignored identity alone is no execution claim.

Execute exactly four distinct parents from the same frozen test binaries:
the original cross-UID owner RPC parent, the synthetic owner/Agentd
write-and-revoke parent, the wrong-initial-cut parent, and the controlled
live Worker/owner/cold-Memory parent. Their identities are hardcoded in the
reporter and frozen in INPUTS.json. Each original parent must pass once with
two filtered siblings. The new single-case binary must pass once with zero
filtered siblings. Every parent must have zero failed or ignored cases.

Only the new single-case parent explicitly sets libtest `--test-threads 2`
so its uncaptured fixture JSON and test result have separate lines even when
the host's default concurrency is one. The selected case remains exactly one;
the original three parent commands are unchanged. This follows the fixed
Rust 1.96.0 formatter at commit `ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`.

The new parent retains its complete actual fixture JSON after its precise
native pass and summary gates. The report binds the actual exported record,
Worker stdout, metadata receipts, cold Memory, checked signed head, Ack and
cut to one another. Python checksums are data consistency checks; owner
signature validation and physical execution remain the native test's job.
Root-owner helpers execute only in the selected hosted qualification job.

## Preserved gates

Retain two test threads, zero retries, original per-test deadlines,
2700-second command bounds, and 90-minute matrix job bounds. The complete
package run and all four explicit parents precede `just fix` and `just fmt`.
No native test runs after those final source tools. Any failure, changed
source, changed executable, missing result, or unresolved cleanup fails the run.

Build six production executables and enumerate all seven packages. Bind
nextest package identities, every test binary and explicit-parent working
directory before the first native test. Freeze every test executable plus
the six production binaries. Preserve hashes and sizes; retain actual
issuer bytes within the original 4 MiB bound. Other executable bytes are
not archived. Preserve selected raw sources, original logs, JUnit, full
inventory, command intents and cleanup state.

The unchanged temporary-root helper has eight controls. The reporter has
39 actual pure controls, including the original 24 and 15 additions for the
fourth identity, single-case denominator, unique fixture report, scope and
byte bindings. These controls execute no native test, owner, model or HTTP.
This new epoch's real native qualification is NOT_RUN at source freeze.

## Interpretation

The expected composed result is one controlled-provider record written
through a real Worker and ordinary Agentd to a separate owner, plus cold
Provisional Memory reopen. A second Worker invocation deliberately attempts
replay only after the first write is confirmed, and must be refused without
another provider request or Memory revision. It is not an uncertainty retry.

Even a passing result grants no external-user consent, VerifiedReplay,
training authority, teacher correctness, semantic adapter quality,
continual-learning benefit, useful-work payment, or foundation model claim.
Authority remains DENY_ALL; the scientific blockers stay open.
