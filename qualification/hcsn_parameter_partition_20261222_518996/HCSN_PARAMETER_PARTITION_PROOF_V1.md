# Exact parameter partition for the retained HCSNPD01 model

## Claim and source boundary

This construction partitions the existing fixed 24-cell, ten-class, eight-point
HCSNPD01 format. The reference decoder is
`codex-rs/hepta-neuron/src/hcsn_pen_phase.rs` at
`0ddf21584f78206eeadfb46951a8c6f8d38fa204` in hepta-private-ci. Its retained
10,664-byte model has SHA256
`2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74`.
The existing 500-byte eight-row fixture has SHA256
`284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10`.
These are existing repository artifacts; their training history is not
reconstructed by this experiment.

The new Python module is a research codec. It neither changes the original
native model decoder nor claims that a storage operation creates a Cell owner,
selects a model or supplies permission to execute it. Its first finite
experiment is prospective at the time this proof is written.

## The existing layout

Every interval below is half-open. Parameters retain their original four-byte
little-endian representation; partitioning performs no floating-point arithmetic.

| Original field | Byte interval | Stored values | Partition owner |
| --- | --- | ---: | --- |
| Magic | [0, 8) | eight bytes | shared |
| Mean and standard deviation | [8, 24) | 4 f32 | shared |
| Two-column interpolation table | [24, 8224) | 2050 f32 | shared |
| Two-coordinate embedding | [8224, 8416) | 48 f32 | two per cell |
| Bias | [8416, 8512) | 24 f32 | one per cell |
| First gain | [8512, 8608) | 24 f32 | one per cell |
| Second gain | [8608, 8704) | 24 f32 | one per cell |
| Ten by 48 readout | [8704, 10624) | 480 f32 | 20 per cell |
| Ten intercepts | [10624, 10664) | 10 f32 | shared |

For cell j in {0,...,23}, collect, in this exact order: its two embedding
coordinates, bias, first and second gains, the ten readout coefficients for
mean feature j, and the ten readout coefficients for terminal feature 24+j.
There are 2+1+1+1+10+10 = 25 stored f32 values, or 100 bytes, per cell.
The shared component concatenates [0,8224) and [10624,10664), giving 8264 bytes.
Thus 8264 + 24*100 = 10664. This includes the entire output head; no hidden
base, adapter, table or intercept is omitted.

## Proposition 1: disjoint and complete byte coverage

The field intervals in the table are adjacent and cover [0,10664).
Within the embedding, j selects the two adjacent four-byte words at coordinates
2j and 2j+1. As j runs from 0 to 23, these pairs partition all 48 words.
Each bias or gain vector has one word per j and is partitioned the same way.

For the readout, let k in {0,...,9} denote the class and let f in {0,...,47}
denote the feature. Its flattened coordinate is 48k+f. Every f has a unique
representation f = 24t+j for t in {0,1} and j in {0,...,23}. Consequently the
map (k,t,j) -> 48k+24t+j is a bijection onto {0,...,479}. Cell j owns exactly
the twenty coordinates obtained by varying k and t. Their four-byte intervals
are distinct and cover the readout. The remaining intervals are shared.
Therefore each original byte belongs to exactly one logical component.

## Proposition 2: exact inverse

Let P concatenate the bytes for each of the 25 components in the fixed order
above, and let A scatter each component into precisely those original byte
positions. By Proposition 1, each destination position is written once with
the byte originally read from that position. Hence A(P(x)) = x for every
10,664-byte image x. This is a byte permutation followed by its inverse; it
does not rely on statistical observations, numeric tolerance, or the fitted
values of the retained model. Exact source identity and magic are additional
input checks in the implementation.

The local content store may deduplicate identical byte strings. The manifest
still contains all 24 indexed Cell references and one shared reference. Reusing
one identical byte string for multiple logical references preserves the proof.
A digest key used at incompatible declared lengths is rejected during assembly.

## Proposition 3: native numerical behavior is preserved by byte restoration

Assembly returns the original full image to the unchanged native decoder. On
the same native execution profile, the decoder sees the identical sequence of
stored f32 bits, and the predictor follows the same operations and feature
order. There is no new numerical approximation in partition or assembly.

This claim does not replace a native execution test. In particular, a
Python float64 diagnostic is not native-f32 equivalence evidence, and results
from a different hardware/compiler/math-library profile need their own checks.
One must not compute the readout as a different per-cell interleaving: the
original 48-feature order is all 24 mean features followed by all 24 terminal
features. Altering that accumulation order could alter floating-point rounding.
The present codec reassembles the original layout and leaves that order intact.

## Bounded assembly contract

The caller independently retains a model pin and a manifest pin. The manifest
is at most 8192 bytes, uses a fixed schema and exact field set, contains exactly
24 ordered Cell entries, and must be the codec's canonical JSON encoding.
Duplicate JSON keys, non-finite constants, non-integer sizes/indices (including
booleans), malformed digests, unsupported schema, missing/extra fields and
wrong component sizes are refused before any component fetch. The fixed
logical payload budget must permit all 10664 bytes before fetching begins.

For each unique referenced component, the callback receives its digest and
exact required length. Assembly checks immutable bytes, exact length and
content identity before scattering. A missing component fails. The final
complete image must match the independent model pin and magic. No incomplete
image is returned. A callback's non-KeyError exception is preserved, so an I/O
failure is not silently reported as an absent object.

This bounds the codec's logical payload, not an arbitrary callback's allocation
or network behavior. The real transport must enforce its own bounded reads,
timeouts and cancellation. Existing callback/cache side effects are not rolled
back. The manifest pin's authorized origin, version selection, retention and
repair remain external responsibilities. Ordinary pin checks here are
functional content checks, not cryptanalytic or quantum-hardness conclusions.

## Finite experiment fixed before execution

The experiment uses the actual retained image and a separately written
field-count oracle. The oracle sequentially splits the original 2664 four-byte
words by the decoder's field counts; it does not call the codec's span builder.
It constructs each Cell's expected byte string from those typed fields, checks
all 10664 destination byte owners and checks exact full-image reconstruction.

The finite cases include: all 25 logical components missing in turn; all 25
with a same-length byte change; every adjacent cyclic Cell swap (24 cases,
with identical byte strings treated as equivalent); short, trailing and mutable
return values for every component (75 cases); all 25 synthetic internally
consistent changed-component manifests against the unchanged original model
pin; named invalid manifest and budget cases with zero fetches; exact propagated
callback failure; and shuffled local-store insertion order. Every negative
fixture that changes its manifest pin does so only to reach format/content
validation, and is explicitly not a newly authorized or trained model version.

The wrapper will retain the first failed case and traceback if an ordinary
Python exception occurs, plus unchanged-input checks and the original execution
identity. Forced process termination or unavailable output storage can still
prevent an in-process failure report and must be taken from the original
runtime status. No observed failure may be removed or used to revise the frozen
candidate's outcome.

## What this resolves and what remains

The constructive result supplies a precise dependency closure and exact inverse
for one actual 24-cell trained backend. Different peers can in principle store
different immutable components, and a node can reconstruct the pinned image
from their union if every required component is retrievable. This experiment
uses a local callback store; it is not an observed network-availability result.

The shared component is 8264/10664 of the image (about 77.5%). Therefore tiny
100-byte logical Cell objects can create substantial request/manifest overhead.
Physical packing or larger transport chunks may be preferable while retaining
logical component references. No throughput improvement follows merely from
having 25 pieces. A complete native model here still needs all 24 Cells and the
shared component; a subset is not claimed to produce the same classifier.
General Hepta Cell interfaces, large models, concurrent model-version adoption,
two-host delivery, replication/repair, and a subsequent real owner-authorized
request using the reconstructed model remain separate blockers.
