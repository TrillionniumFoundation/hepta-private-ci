# Frozen native linear inference qualification

This is a finite arithmetic qualification and an engineering regression on a
previously evaluated candidate. It performs no training, hyperparameter search,
new holdout evaluation, production adoption, or recursive self-improvement test.

## Freeze and execution order

`qualify.py --protocol-only --output /absolute/new-freeze` records SHA-256 hashes
of this file, `README.md`, `qualify.py`, and `linear_q24.hepta`, together with the
compiler pin and retained input identities. This mode performs no native calls.
Publish the reviewed source and this manifest before the formal execution.
The formal runner rejects any change to the frozen specification. A digest binds
bytes; the publisher must separately retain the Git publication record.

The optional `--development-smoke` mode has exactly eight manually constructed
cases and sixteen native calls, recorded in a separate output directory. It does
not execute the formal numeric corpus or read the retained confirmation rows.

## Native numerical domain and expected corpus

Use Linux x86-64 and clean Hepta commit
`1f42d962952a9ab76ac9d09be453d074e587b7fb`. Assemble the HIA source with the hosted
Python assembler, verify Core, and build both native object and shared artifacts
with `foreign_buffer_exports=(("cell_linear_infer", 4160),)`. The shared artifact
is called through ctypes on exclusive live byte buffers with adjacent canaries.
The oracle uses exact `Fraction` values and its built-in ties-to-even rounding.

There are **397 numeric cases**, of which **368 are valid and 29 are rejected**:
all widths 1–256; both maximum sums; signed near-zero margins; signed half-even
ties and adjacent integers; cancellation; zero controls; 64 seeded vectors and
eight reversals; unrestricted output placeholders; malformed lengths, headers,
and first/last numeric coordinates. Seed: `20261214`. The invalid coordinate
cases include the minimum and maximum signed i64 values. Every rejected frame
must preserve all its original bytes. Every successful frame may change only
the three specified output words. The entire response must equal the oracle.

Execute each case twice from identical fresh buffers and require identical
status/output, intact canaries, and agreement with the exact reference. The
numeric corpus is fixed; no failing case may be removed or replaced.

## Retained candidate regression

Supply the original archive using `--retained-archive`; its SHA-256 must be
`e0af1ac22eedf672c58605ce52a8a843663a5b0f0c72a513f4f8446aa52df30a`.
Read only the two exact regular-file members named in the runner, verify their
fixed SHA-256 digests, and load NPZ arrays with `allow_pickle=False`.
The five signed Q24 parameters are fixed at
`[12631769,16455633,-34226729,7916317,-970537]`, ordered as four cue coordinates
followed by the bias. The 4,096 stored cue rows are binary64; append exact bias 1
and quantize each coordinate with exact ties-to-even rounding at scale 2^24.

For every row, obtain the accumulator, rounded logit, and choice from the native
HIA function. Require equality with the exact oracle and with the archived
`decision_native`. Record the original-feature rational logit and its exact
feature-quantization error bound. All sufficient-margin sign checks must pass.
Record goal agreement descriptively; it is not a new statistical comparison.

Each retained row is executed twice. The formal run therefore contains **4,493
cases and 8,986 completed native ABI calls**: 794 numeric plus 8,192 retained.
Compiler builds, host array operations, and oracle calculations are not counted
as native inference calls. These are old observations; no independence, new
generalization gain, model improvement, or RSI result is inferred from replay.

## Evidence and failure handling

Record every input frame, expected output, both actual responses, statuses, and
canary outcomes in JSONL, plus a deterministic gzip copy. Retain source snapshots,
Core bytes, object/shared artifacts, build receipts, compiler module hashes,
Python/linker identity, candidate/input hashes, and actual started/completed call
counts. The output directory must be new and is never overwritten.

A Python exception writes a `FAILED` report and retains the completed prefix.
An abrupt process/native failure may leave an unfinished `STARTED` report and
partial JSONL; this cannot be counted as a passed execution. No automatic retries
or result-selected reruns are part of the formal protocol.
