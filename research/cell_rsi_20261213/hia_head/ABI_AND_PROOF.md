# CellHead Q24 numeric core: ABI and arithmetic proof draft

Status: protocol draft for root review; no new HIA head qualification has run.

## Pinned subject and scope

The inspected `codex-rs/hepta-neuron/src/cell_head.rs` is 11,391 bytes, SHA-256 `1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7`. It is unchanged between audited main `e76b324a27d8fdb4a3aeddbf2794123c860c48d5` and root-reported main `b49ecb2b7b88c95a855572b815bc514ac8413ca2`. The latter main movement contains only Matrix tests, according to the root's delta review.

Port only the numeric affine part of `CellHeadV1.evaluate`: action logits, value, nonnegative uncertainty, output range rejection, and strict uncertainty-greater-than-threshold abstention. Preserve width 1..4096, actions 1..16, input/weight/bias magnitude at most `8Q`, threshold 0..`8Q`, with `Q=2^24`. Identity, cell membership, generation, encoder/head/action digests, immutable model construction, serving owner, and adoption are outside this numeric frame.

## Proposed bounded frame

One little-endian byte frame, exclusive writable memory owned by the caller. Header is 64 bytes:

| Byte offset | u64 word |
|---:|---|
| 0 | Version, must be 1 |
| 8 | Feature width D, 1..4096 |
| 16 | Action count K, 1..16 |
| 24 | Abstain threshold, 0..8Q |
| 32 | Reserved, must be 0 |
| 40 | Reserved, must be 0 |
| 48 | Output abstain flag; initial contents ignored |
| 56 | Reserved, must be 0 |

Let R=K+2. After the header: D signed i64 features; R*D signed i64 row-major weights; R signed i64 biases; R signed i64 output scores. The first K output scores are logits, followed by value and uncertainty. Initial score slots are ignored.

The exact frame size is `64 + 8*(D + R*D + 2R)`, at most 622,944 bytes. A successful call changes only the R output score slots and byte range 48..55. All other bytes remain identical. The weight parameter count is at most 73,728, within the original limit 262,144.

Supported export: `cell_head_evaluate`. Actual native descriptor ABI:

```c
void cell_head_evaluate(uint64_t *argument_slots, uint64_t *result_slots);
// One 16-byte mutbuf argument: [valid_buffer_address, byte_length].
// One 16-byte result area: result_slots[0] is the status.
```

Status 0: numeric success. Status 1: malformed frame/header/shape or out-of-domain input parameter. Status 2: affine output outside [-8Q,8Q], or negative uncertainty. No direct mapping to owner/digest/generation errors is claimed. The second result word is not part of the result contract.

Argument slots, result slots, and the frame must be valid, live, suitably aligned where required, mutually disjoint allocations. The frame is an exclusive borrowed buffer for the entire call: no concurrent writer. This is not a foreign-pointer validity test or a general memory-safety claim.

## Exact replacement for i128 accumulation

The original Rust row computes `S = b*Q + sum(x_i*w_i)` in i128 and then `trunc_toward_zero(S/Q)`. It does not round each product. A naive i64 sum is invalid: 4096 maximal positive products can reach `2^66`, before bias.

For each product p, calculate signed i64 truncating quotient and remainder:

```text
q = trunc(p/Q)
r = p % Q
if r < 0:
    q = q - 1
    r = r + Q
```

Then `p=q*Q+r`, with `0<=r<Q`. Accumulate `A=b+sum(q)` and `Remainder=sum(r)`. Normalize once after the row:

```text
A = A + Remainder // Q
Remainder = Remainder % Q
score = A + 1 if A < 0 and Remainder != 0 else A
```

Proof of bounds:

1. `|x|,|w|,|b| <= 8Q = 2^27`. Each product satisfies `|p| <= 2^54`, safely representable in i64.
2. The Euclidean quotient satisfies `-2^30 <= q <= 2^30`; when a negative truncating remainder occurs, the correction cannot move q below that bound because `p >= -2^54`.
3. At every partial sum, `|A| <= 2^27 + 4096*2^30 = 2^27 + 2^42 < 2^43`.
4. At every partial sum, `0 <= Remainder <= 4096*(Q-1) = 2^36-2^12 < 2^36`.
5. The normalization carry is at most 4095, so the conservative final bound is `|A| <= 2^42+2^27+4095 < 2^43`. No intermediate approaches signed i64 limits.
6. Normalization gives exactly `S=A*Q+r`, where `0<=r<Q`. For A>=0, truncation is A. For A<0 and r=0 it is A. For A<0 and r>0 it is A+1. Therefore the final score exactly matches Rust's single signed i128 division by Q.

The proof applies independently of product order, including cancellation after an intermediate sum that would overflow naive i64. Reject after final truncation, exactly as Rust does: a value slightly beyond a score boundary before division can still truncate into the accepted range.

## Failure atomicity

Phase 1 validates the complete header, exact frame length, all features, all weights, all biases, and threshold before any frame write. Phase 2 computes and validates every row output without writing any score, including the final uncertainty constraint. Phase 3 recomputes those same rows and writes scores, then writes `uncertainty > threshold` as 0/1. Exclusive ownership and disjoint input/output ranges make the second calculation identical.

Thus statuses 1 and 2 leave every frame byte unchanged, including when the last row fails after earlier valid rows. Unexpected machine faults are qualification failures; this is not crash-atomic persistence.

## Implementation constraints

Use the existing pinned native compiler `b1c851a0896fa6071f800e1146c3c27d0c6cf85059e9a6281b46d42908a3f59f` unchanged. Reuse the checked unrolled `word` and `put` source bodies from the prior candidate `22d9961785d2065f71bf177cca455c5e94c180e68ecdfa92922a414178c3fd98`. No unchecked/wider load primitive or compiler alteration is needed. Scalar helpers and loop variables use the proved i64/u64 bounds. No main/src edits or production dispatch changes are planned.
