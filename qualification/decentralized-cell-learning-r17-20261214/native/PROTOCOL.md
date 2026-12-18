# R17 native block qualification protocol

Frozen before replay outcomes. Baseline: `4740b5d39213ee9e807586de92b5119c446a5e18`.

## Question

Can one pinned 27-class Q24 affine snapshot be evaluated by unchanged native
`CellHeadV1` instances, each with at most 16 action rows, without changing the
global score vector or first-index argmax?

The qualification calls actual `SharedEncoderOwnerV1` and `CellHeadV1` owners.
It creates no production model owner, optimizer, adoption permission, settlement
event, or live teacher connection. A current-source build additionally validates
each block using actual `HeadLearningContractV1`.

## Registered conditions

1. One snapshot, common feature order, encoder/generation, normalization,
   target units, objective and prior. Every coefficient and bias is copied
   exactly from the snapshot. Blocks partition the unique ordered action IDs.
2. Blocks are contiguous, with widths 16 and 11 for the real 27-label snapshot.
   The two extra value/uncertainty rows are zero. This is a numerical replay
   convention, not calibrated uncertainty or permission to act.
3. One shared feature batch is addressed to all block Cell IDs. The port reads
   a supplied feature artifact; this is not a new encoder inference.
4. Every native block must succeed, return its expected width, and not abstain.
   Any native error refuses the global decision, even if other blocks succeeded.
5. Concatenate raw logits in global action order. Strictly greater replaces the
   winner, so exact ties keep the first global index. No local softmax, per-block
   centering, rescaling, clipping, or confidence ranking is permitted.
6. Match every actual integer logit against an independently computed reference,
   as well as the global winner. Retain native head/action/input/feature digests.

## Experiments and refusal controls

- A pinned 61-feature, 27-label ridge snapshot handed off from the R16 replay,
  up to 256 fixed binary queries. Record exact training identity and coefficient
  hash. Additional snapshots are separate cases, not silently substituted fits.
- Small exactly representable profiles: cross-block tie, winner in each block,
  nonbinary truncation across bias, negative scores, and valid parameters whose
  dot product exceeds the native output range. Expected refusal is explicit.
- Native head width is never raised. No full-workspace build is requested.
- Use original `just test -p codex-hepta-neuron` with filters for affected owner
  paths when validating Rust tests. Do not run `cargo test` directly.
- Actual sources, compiler, library hashes, command, profile hash, binary hash,
  per-query receipts, exit status and wall time are recorded. A reused historical
  rlib may demonstrate only an explicitly hash-matched numerical source path;
  it is not evidence that the whole R16 crate has been rebuilt.

## Mathematical rejection of a general one-child shortcut

Let block A contain scores x and -x, and block B contain constant 1/2.
On x=-1, 0, 1, the correct winning blocks are A, B, A. A two-action affine
router cannot produce that order: the difference of its two affine logits is
affine, so its middle value is the mean of its endpoint values. All values are
representable within the unchanged Q24 bounds. Existing equal-child-width
requirements can be met by padding B with -1; the counterexample still holds.

This is a representational counterexample, not a claim that no learned router
can be useful or that a richer circuit cannot implement the piecewise function.
