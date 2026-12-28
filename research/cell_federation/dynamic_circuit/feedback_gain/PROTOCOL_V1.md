# Finite actual-feedback native gain controls V1

This protocol is frozen before any build or execution of the new extractor.
It qualifies source-derived numerical bounds only. It executes no prediction,
Cell transition, HIA program, utility trial, or risk reservation.

## Operator and source

DERIVATION_V1.md specifies the actual HMCELL3/hard-tanh reference function,
three independent value/feature/Memory inputs, route-variation terms and
physical error. The native extractor reads MemoryCellArtifactV1's actual
private immutable tensors, copies the full local coefficients and actual
anchor, constructs all sixteen rounded comparison matrices, and calls the
existing native WeightedGainProfileV1 for each.

The weights passed to that profile are Q24 words Q, representing physical
weights one. Its target is exactly111/128. Matrix entries round upward; actual
states still use their original half-up contract. Every successful extractor
result includes the actual artifact borrow, complete function identity,
coefficients/anchor, products G, noise J, all matrices and physical error
numerators over128 Q^2 S. No current-query observation substitutes for these
uniform bounds.

The exact complete fixture arrays are in PROTOCOL_V1.json and the frozen
Rust controls. E07 freezes the whole U artifact, changing only its first
selected head word among4090,4093,4096. Thus both T/J endpoint conditions are
actually checked, rather than inferred from three displayed numbers.

E08 supplies a complete eight-input/two-hidden/four-head artifact with
G=(1,Q-1) and J=2Q for output zero. Local Cell zero has sum3Q/4. The continuous
row reaches111/128, while independent upward rounding makes the native
comparison one Q24 word larger; refusal is the expected result. The protocol
never relaxes the exact threshold to turn this conservative refusal into success.

## Fixed matrix

Eight controls cover the real four-head tensor family, explicit state-dependent
routing entries, gain excess, independent noise excess, five actual profile/domain
refusals, immutable actual-input binding, three fully specified endpoints, and
the conservative outward-rounding boundary.

First-attempt actual method requests and returns are:

| Method | Entered/returned | Accepted | Refused |
|---|---:|---:|---:|
| HMCELL3 decode |12|12|0|
| Complete feedback derivation |14|6|8|
| Native common profile |7|7|0|
| Native full matrix check |97|96|1|

The97 checks are96 successful calls within six accepted16-vertex derivations
and the first refused check in E08. Seven other derivations reject before a
profile/check call. Exact per-control counts are in the JSON.

The observations form a nested actual call stack: a derive request can contain
profile/check requests before its own return. All260 entry/return records and
eight summaries must be present, unique and contiguous. A failed or unfinished
prefix is retained, with unobserved internal work unknown. Static maxima do not
replace actual observations.

## Execution and failure

One fresh source-bound three-crate leaf is prepared from the actual commit.
The existing exact source/lock/template validation and owned-PID wait4 helper
are copied from their pinned Git source. Only
memory_model::feedback_gain::tests:: is selected. The old tests remain outside
the filter. Compilation, complete command wall/CPU, raw stdout/stderr, JUnit,
every method record, binary and source-before/after remain retained.

Stock local nextest retry_limit=1 and no-fail-fast behavior are preserved.
Any retry, failed attempt, unknown status, skipped required case or unmatched
record disqualifies first-attempt success. There is no outer rerun or parameter
change. If every selected case uses the stock second attempt, method maxima are
24 decode,28 derive,14 profile and194 checks; such a run still fails the stated
first-attempt qualification. All real costs remain recorded.

The command budget is1200 seconds and outer budget1800 seconds. Testing is
single-threaded. The final exact START_COMMAND and complete source archive
must be independently reviewed before launch.

## Limits

This closes the derivation of matrices from a registered actual tensor/profile
when the finite gate succeeds. It does not implement head adoption, runtime
source rights, stale parameter/history admission, online learning or utility.
The following online-edit owner work remains separate. No earlier evidence
is reclassified, replayed, or combined into new model training.
