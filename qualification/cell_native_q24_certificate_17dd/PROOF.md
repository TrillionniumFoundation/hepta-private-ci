# From the affine ridge certificate to the actual Q24 head

Status: source `6778e7d579ee6b7e6fcfe15ade036ac7f8e71c26` passed the scoped
329-test native package gate, final fix and fmt with unchanged source. See
[the qualification record](README.md) for exact scope and the earlier compiler
failure. The base is published Hepta commit
`64b790b87e799adfa184652a9a32020ff10b4a1d`.

## The implemented arithmetic

[`cell_head.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/64b790b87e799adfa184652a9a32020ff10b4a1d/codex-rs/hepta-neuron/src/cell_head.rs)
accumulates a complete output row in checked i128, including the bias, then
performs **one** signed integer division, toward zero. It rejects outputs
outside `[-8Q,8Q]`, and rejects negative uncertainty. It does not clip them.
Here `Q=2^24`; all stored inputs and parameters are signed Q24 integers.

For row i and action channel r, write

```
A_ir = B_r Q + sum_j W_rj X_ij       (an integer, Q48 units)
u_ir = A_ir / Q^2                    (real affine prediction)
v_ir = trunc(A_ir / Q) / Q           (actual Q24 prediction)
```

Set `g_i = gcd(Q, X_i1, ..., X_id)`, with `gcd(Q,0,...,0)=Q`.
The accumulator and its signed division remainder are multiples of `g_i`.
Therefore, with `e_i=(Q-g_i)/Q^2`,

```
|u_ir-v_ir| <= e_i <= (Q-1)/Q^2 < 2^-24.
```

There is no factor d in this rounding bound. In particular, if every feature
in a row is an exact integer in real units, `g_i=Q` and this error is zero for
**every** Q24 parameter choice, not merely for the current candidate.

## The objective and its comparator are explicit

This profile covers the existing unit-weight, SUM-ridge, one-hot action
objective. There are n<=256 examples, k<=16 action channels and d<=64 features;
the fixed parent is P and the explicitly supplied ridge coefficient is L/Q.
Value, uncertainty and the abstention threshold stay frozen. In the objective
notation below, W denotes the augmented action coefficient matrix `[weights | bias]`;
the existing ridge objective and residual kernel regularize bias as well.

Let `J_a(W)` be squared action loss using u plus `lambda ||W-P||_F^2`.
Let `J_n(W)` use v and **the same** regularizer. Define Theta to be the finite
set of Q24 action parameters satisfying the head parameter bounds and whose
full native head execution succeeds on every specified training example.
Other already applicable parameter restrictions may further reduce Theta,
provided that the certified candidate belongs to it. The certificate does not
establish task success, generalization, routing quality, or adoption authority.

Requiring the candidate's successful native executions makes Theta nonempty.
The comparator is `min_{W in Theta} J_n(W)`, not a model with arbitrary real
parameters, output clipping, changed feature coordinates or a different data set.

For a valid comparator, `|v_ir|<=8` and its target y_ir is 0 or 1. Thus

```
| (u_ir-y_ir)^2 - (v_ir-y_ir)^2 |
    <= 2 |v_ir-y_ir| e_i + e_i^2.
```

Exactly one channel has target 1. Summing gives a uniform allowance

```
B = sum_i [ (16k+2)e_i + k e_i^2 ].
```

The existing integer residual certificate supplies `G >= J_a(C)-min_W J_a(W)`
for the candidate C, where the affine minimum is unconstrained. Since every
valid native comparator also satisfies `J_n(W)>=J_a(W)-B`,

```
J_n(C) - min_{W in Theta} J_n(W)
  <= G + (J_n(C)-J_a(C)) + B
  <= G + max(0, J_n(C)-J_a(C)) + B.
```

This direction is essential: native output rejection is part of the comparator
domain. No assertion about the optimum of a silently clipped model is used.

## All extra quantities have exact integer forms

The prior cancels in the candidate's loss difference. Let

```
S_n = sum_ir (native_score_q24_ir - target_q24_ir)^2
S_a = sum_ir (A_ir - target_q24_ir Q)^2
D   = max(0, S_n Q^2 - S_a)
T   = sum_i [ (16k+2)(Q-g_i)Q^2 + k(Q-g_i)^2 ].
```

The new allowance is `(D+T)/Q^4`, an exact nonnegative Q96 integer ratio.
All sums fit u128 under the validated bounds: successful native execution
implies `|A_ir| < 8Q^2+Q`, hence `|A_ir-target_ir Q| < 10Q^2`;
n*k<=4096 gives `S_a < 409600Q^4 < 2^115`. The rescaled native loss has
the same upper bound. Implemented multiplication/addition also checks overflow.
Adding this allowance to G uses upward rounding only and
returns the existing canonical binary mantissa/exponent bound.

At maximum n and k, replacing each g_i by 1 gives B about 0.00394 in the **SUM**
loss scale. This is a worst-case mathematical allowance, not measured error.
The implementation uses the actual feature lattice and exact candidate loss,
so integer-feature examples have zero additional allowance.

## Genuine batches and actual execution remain necessary

The implemented public method accepts original parent-generation fit samples and
candidate-generation batches created by real `SharedEncoderOwnerV1` instances.
It rebuilds bounded private moments and compares the complete row identities,
Gram matrix and RHS to the existing statistics. For each corresponding pair,
input digest, feature digest and actual feature values must agree; no generation
is relabeled. The candidate's `CellHeadV1::evaluate` then checks binding and all
output channels. A digest of those actual outputs describes this local replay.
Native evaluation happens before computing the candidate's affine squared
error, so rejected outputs never rely on the successful-output u128 bound.

Rebuilding moments, hashing, and executing the heads are included in the new
certificate operation's elapsed time; the original creation of the batches is
outside it. This is a training-set numerical replay, not independent holdout
evaluation and not a proof that an untrusted remote worker executed anything.
Source row IDs and teacher labels retain their existing caller-assertion status.
Every returned certificate has DENY_ALL authority.

## A small objective error does not guarantee the same action

For a strict affine winner, a margin greater than `2e_i` suffices to preserve it
under truncation. Without a margin, two different real logits may both become
zero and the first-index tie rule can select another action. For example,
raw accumulators `[-1,+1]` produce real logits `[-1/Q^2,+1/Q^2]` but native
scores `[0,0]`. The new certificate makes no accuracy or chosen-action guarantee.

## Qualification

The accompanying exact Fraction control checks reduced-scale remainder bounds,
the loss-transfer inequality and a concrete action-tie counterexample. Five new
native controls independently cover genuine batches, adjacent generation,
altered rows, output rejection, integer-feature bounds and upward addition.
The full Neuron package passed 329/329 tests, with no skipped tests; this does
not substitute for real teacher/task evaluation or a remote-work verifier.
