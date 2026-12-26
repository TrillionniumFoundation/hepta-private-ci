# Equal-byte local correlations with every owner at the root

This is an offline replay of the same 24 public feedback arms. Keep the
eight original task partitions intact and cyclically rotate which owner
is the root. Use each root's actual local contribution uncompressed, then
the next seven owners in cyclic order. Recompute all eight owner upload
costs using the [four exact row codecs](../direct_rows/PLAN.md) in the
offline comparator only. The cap for root r equals the sum of the other
seven minimum frame sizes. Retain the original bitmap cap in the ledger.
Every candidate and control under the same root must use identical frame
shapes, directions per budget, count exchange, validation and decision
traffic, with no additional statistic sent to any owner. Report all
infeasible root assignments. Freeze programs before fitting and fitted
model stamps before target scoring. Earlier results are already visible.

## Shared training mechanism

Replay the [8-bit diagonal line search](../direct_line/PLAN.md) with
penalty 4, including its exact integer loss-change check. For each owner
rotation, reuse the byte-identical setup and immutable integer rows
across controls. Report initialization and retained memory separately.
Charge setup, integer preparation and communicated bytes to every
standalone result. Recompute the root preconditioner and all candidate
proposals for each method. Require bitwise recovery of the previous
root-zero diagonal result, including rejection behavior and packet costs.

Let D be the root's existing summed nonnegative unregularized diagonal
and A its own untransmitted design. Within a chosen prefix J, rescale
nonzero columns of A to have squared norms D. Call that scaled matrix W.
Use

    P = 4I + diag(D - rho * diag(W.T @ W)) + rho * W.T @ W

on the prefix and keep the prior diagonal outside. For local zero columns
leave the whole global diagonal contribution in place. Use the equivalent
closed form for the diagonal remainder to avoid cancellation. Prove the
positive lower eigenvalue bound and measure the smallest numerical
eigenvalue. Apply this metric to the same quantized global gradients,
charge factorization and triangular solves, and make no use of private
statistics from other owners beyond the existing packets.

## Five equal-cost methods

- The original diagonal, rho = 0.
- The structural prefix of 65 columns, rho = 1/2 or 1.
- All 321 columns, rho = 1/2 or 1.

The primary uses the structural prefix with rho = 1. This confines the
estimated correlations to the shared binary history and intercept.
Everything else is a control. Do not choose a root or shrinkage level
using target scores.

## Endpoints

Within each root report proposed and accepted steps, exact objective
gap, coefficient error, residual certificate, wall time, memory, target
task-weighted Brier, strict >.5 hit, maximum clipped probability change
and action changes. Compare with the diagonal control at identical cost
and with the pooled solution, shared anchor and full-precision averaged
baseline. Count how often a lower training gap accompanies lower target
Brier and how often it does not. Test whether the primary improves
Brier over the diagonal on every arm and stays within .001 of central
Brier, including all roots. Preserve all cases and worst changes per
arm, by domain, and for the six primary pair arms. Count distinct arms,
not rotations, as independent coverage. The rotations reuse labels and
are sensitivity tests. No cross-host transfer or claim of privacy.
