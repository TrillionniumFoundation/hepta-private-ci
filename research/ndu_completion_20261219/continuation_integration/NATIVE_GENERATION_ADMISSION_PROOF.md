# Capacity admission and post-execution error review

This source-level argument accompanies the independent semantic candidate as
composed in native source manifest
`e4c33d433ea2c46435604d28bebaa4735488d46aafae94d6527aec330055984f`,
against base commit `3994addd91595c2f2f0b4b9498ae3e8e2d5ceb50`.
HeptaRuntime gate job `1a290ebcafe` built the same-source codex CLI and passed
all 166 package tests with zero skips. The exact
[gate receipt](../continuation_runtime/native_capacity_v1/GATE_RECEIPT.json)
has SHA-256 `ff077da6be54d8e050b0e7cf029bf1946a7b41077ed2700db90a892414366c18`.
The later eight-file fix/format delta was independently reviewed and applied;
tests were not repeated after those mechanical changes, as required by
AGENTS.md. Original GitHub CI on the final published head remains pending.

## Constructible output states

For a declared mask selecting n fields, the shortest compact JSON object has
length

`2 + max(n - 1, 0) + sum(name_bytes + minimum_bytes + 5)`.

Two bytes are braces. Each selected pair needs two quotes around its ASCII
name, a colon, two quotes around its string value, and the minimum content.
The names are restricted to ASCII letters/digits/underscore. Repeating a
non-whitespace ASCII character realizes every positive content minimum, within
the already checked maximum. Hence this is both a lower bound and a
constructible witness, including two bytes for the zero mask. Every declared
mask is checked against maximum_output_bytes.

## Prompt-capacity bound

Let R(t,s,a,v,p) be the shared renderer's byte length for the actual task t,
session, fields/profile binding, state s, action a, version v and previous raw
output string p. Admission enumerates every real state/action pair and requires

`R(t,s,a,u64::MAX,"") + 2 * maximum_output_bytes <= 32768`.

The task and all fixed fields are actually JSON serialized, so arbitrary task
or instruction escaping is counted rather than estimated. A real version has
no more decimal digits than u64::MAX. Session identity is the actual supplied
identity; state and action are the actual declared indices/instructions.

For a valid raw JSON byte sequence p, the default string serializer adds at
most one escape byte per original byte, excluding the surrounding quotes that
are already present for the empty previous string. The only raw ASCII control
bytes allowed in valid JSON are tab, carriage return and line feed outside
strings; these use two-byte escapes when embedded. Controls inside a JSON
string have already been escaped in the raw sequence. Quotes/backslashes also
expand by one byte. Other ASCII and UTF-8 bytes are copied by the default
renderer. Therefore `R(...,p) - R(...,"") <= 2 * len(p)`.

The locked serde_json version is 1.0.157. Its actual default string escape table
and writer were inspected in the primary source:
https://github.com/serde-rs/json/blob/v1.0.157/src/ser.rs
(Git blob 053f95a29080e58316d7d52011f97fe02424387f). The boundary and
whitespace/control/Unicode tests exercise this premise; no external serializer
or alternate escaping implementation is used in admission.

The initial previous string is empty. A later previous string is used only
after the actual native output passed JSON parsing and its declared raw byte
limit. Thus every later rendered prompt fits the native byte bound. Actual
prompt construction still checks its length. A declared output limit of 16 KiB
is conservatively rejected because its doubled reserve leaves no room for the
envelope. This is intentional conservative admission, not an estimate of the
typical response length.

## Every remaining question-mark propagation

The native generation implementation has these fallible operations:

| Operation | Why it cannot discard an already executed prefix after admission |
| --- | --- |
| Prompt-capacity admission | Occurs before execution-owner construction, any modeled charge, native reservation or dispatch |
| Execution owner construction | Numerical validity, work bounds and initial feasibility are checked before the first attempt |
| `plan(snapshot)` in the loop | The owner is local and is Ready at each loop entry. Initial feasibility was checked by construction. A selected refinement's positive-support successors all have feasible continuations in the finite solver. Successful observation chooses one such successor and preserves the reduced budget/horizon. The exact current snapshot is passed |
| `profile.prompt` | The same immutable profile generated the model, so the selected state/action exists. Its renderer is shared with the all-action capacity check above. Only a previously accepted bounded JSON output can reach a later iteration |
| `begin(decision.before)` | No await or owner mutation occurs between plan and begin. It repeats the same query on the same local owner snapshot; exact costs and action identity are unchanged |
| `stop` after native Err | Begin installed the pending decision. The native call only receives the separate durable owner; it cannot mutate this finite owner. The exact decision version is supplied |
| `stop` after feedback error | Projection errors occur before owner mutation. Refinement/emission checks return errors before changing pending state. The sole branches clearing pending state return successful feedback, so they do not enter this stop path |

Finite horizon is at most 32, so at most 33 begun versions occur and version
increment cannot overflow. Each continued refinement decreases horizon and
budget according to an already feasible solver action. Loop exits occur only
after a successful stop or sealed emission; the final nonterminal-phase error
is consequently unreachable under these local invariants.

The actual native call's errors are always handled into a report with the
attempt's fixed identity and modeled charge. Available native observations are
retained; unavailable observations remain absent. None of these arguments
reclassifies unknown physical usage as zero or authenticates a validator using
a digest.

## CLI delivery and unavoidable process failures

Profile/task admission can return the ordinary CLI error before any attempt;
there is no fabricated empty execution report. Once run_generation returns a
report, its JSON representation contains derived structs, strings, integers,
options and finite modeled values, without fallible custom serialization or
non-string map keys. A failed execution report is printed before the CLI's
unsuccessful exit. The new capacity-error snapshot checks the ordinary
pre-admission error path.

Process crashes, allocation failure or a closed stdout can still prevent report
delivery. Physical observations already committed by the native driver remain
recoverable from the journal. This review makes no guaranteed-delivery claim.

## Executed validation and remaining CI

All three minimum-JSON tests passed. Both profile tests passed: the exact
conservative boundary with a longer later action, escaped task, actual session
and maximal version width; and accepted JSON with raw whitespace, escaped
controls and Unicode. The real Agentd/App Server test passed the 24 KiB task /
16 KiB output-limit counterexample before its successful calls, checking zero
provider requests and unchanged journal bytes. The actual CLI process test
passed the same admission failure and its inline stderr snapshot. Native
transport failure, attempted-action cost retention, and exact replay were also
covered in the 166/166 passing package run.

The same-source CLI build, scoped fix, formatting and the real Bazel lock update
all exited 0. Cargo.lock and MODULE.bazel.lock remained byte-identical through
the final gate. The post-format source manifest was frozen as
`48e4304d4c772b87c01605431996eb5f368fb55879b3fd3e39cd441b322f681c`.
[The mechanical review](NATIVE_MECHANICAL_REVIEW.json) records the eight exact
before/after identities; no Rust tests were repeated after formatting. This
documentation update does not change that tested source or its immutable
snapshots.

The native run used a task-owned, mode-0700 canonical short temporary directory
to satisfy macOS socket path bounds. The earlier failed runs remain retained.
Original GitHub CI, including the actual Bazel test launcher path, must still
pass on the final stable published head. Native Cargo tests and Bazel lock
resolution do not replace that gate. The process tests use mocked provider
responses and establish wiring and structural contracts, not neural quality.
