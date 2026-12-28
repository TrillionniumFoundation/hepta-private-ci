# Native common weighted gain: finite execution protocol V1

The scientific contract is `SCOPE_V1.md`; the implementation and twelve
boundary controls are frozen in `weighted_gain.rs` and
`weighted_gain_tests.rs`. These are new native arithmetic controls.
The earlier live feedback trajectories and D01-D04 exact-rational experiment
remain separate and are not rerun.

## One real crate gate

Use one fresh, source-bound leaf containing the complete `hepta-neuron`,
`hepta-types` and `hepta-infer-core` crates. Preserve the original package
metadata, workspace lints/profiles, used dependency declarations and lock
versions/checksums. Reuse the previously reviewed ridge process helper and
leaf templates at exact Git revision
`2cbd4cadb1e2bf5b3d500721f680adfc383a60c5`.
Their copies and actual imported paths are included in the source freeze.

Run the repository's `just test` recipe with a new target directory,
`--locked --offline --release --lib -p codex-hepta-neuron`, the filter
`test(weighted_gain::tests::)`, one test thread and complete immediate
stdout/stderr capture. No older model test is selected. Do not substitute
a Python reimplementation or only compile an unrelated standalone matrix.

This is one scoped build/test invocation, not one Rust compiler process.
The whole owned command's wall time, exact PID wait4 usage, original compiler
diagnostics, actual executable, JUnit and numerical call prefixes are retained.
These costs do not establish a training-speed or end-to-end throughput result.

## Fixed cases and call accounting

`PROTOCOL_V1.json` lists G01-G12, exact test names and per-method counts.
On a complete successful first attempt there are 17 profile-constructor
entries/returns and 22 matrix-check entries/returns. Of these, five
constructors and eight matrix checks intentionally refuse their input.
There are 78 individual call records and twelve completed control summaries.

The stock nextest local profile retries once and is not weakened or replaced.
Thus the hard static method ceilings across both stock attempts are 34
constructors and 44 checks. Any retry, failed attempt, unexpected status,
missing or ambiguous attempt information rejects first-attempt qualification,
even if nextest's final exit is zero. All real stock retry cost and raw output
remain in the evidence. There is no extra outer invocation or success retry.

Call-entry records precede the real Rust method and return records follow
its return. A missing return or missing completed summary remains incomplete;
it is not assigned zero work. Duplicate attempt sequences are preserved.
Accepted arithmetic call totals require unique complete traces, exact
registered counts, successful native assertions and first-attempt evidence.

No registered control calls Memory prediction, HIA, an owner, a provider,
a risk API or a training solver. G11 checks the declared birth matrices; it
does not create or retire a live Cell. The five ramp points are exactly
representable Q24 quarters. Its excessive 3/5 outgoing gain is rounded upward
before rejection, so it is not silently changed into an exact 3/5 Q24 value.
The current u64/u32 types and dimension cap make ProductOverflow,
LimitOverflow and ShapeOverflow unreachable defensive branches. These twelve
controls do not claim coverage of every error branch. SumOverflow is reachable
and is exercised with two real maximal products.

## Acceptance and original-byte retention

Before launch, bind every current source to Git and every reused helper to
its exact source revision. Validate leaf templates against the original
workspace. Freeze the exact command, environment overrides and original
local nextest configuration. The new leaf must have no old JUnit report.

After the owned command terminates, retain its raw streams and all available
call/summary prefixes before interpreting JUnit. Bind and inspect the exact
new JUnit bytes. There must be exactly one testcase for each of the twelve
registered names. Only ordinary successful output/property children are
accepted; retry, failure, error, skip or unknown child elements refuse
qualification. Actual status lines must include plain PASS and no TRY,
FLAKY or other status for every case. Optional progress ordinals do not change
which name/status is being checked.

Require the exact registered trace counts, contiguous per-control sequence,
paired entry/return methods, matching return outcomes and actual summaries.
Verify the source and leaf again after the command, then retain the unique
actual neuron test executable from the fresh target directory. Failure in
execution, collection or source verification remains a failed result with
all original files. Do not modify an earlier result or rerun its command.

## Scope after a pass

A pass establishes the bounded native row-comparison behavior exercised by
these cases and a real compile of the actual crate surface. It does not
derive the supplied matrix from an arbitrary artifact, bind the profile to
an existing runtime owner, prove a domain, establish useful training, certify
source permission or close a whole-workspace gate. Those are subsequent
interfaces with their own source and execution budgets.
