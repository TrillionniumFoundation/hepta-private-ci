# Exact structural Gram blocks versus diagonal preconditioning

Continue the [capped distributed solves](../direct_pcg/PLAN.md). Keep all
24 public feedback arms, ownership assignments, task rosters, test labels,
four mandatory final verification payloads per two owner links (one
broadcast and one return per remote owner), and prior encodings. Use the
same total training cap C equal to a single raw upload from the seven
non-root owners. Freeze source before fitting and fitted digests before
scoring. Earlier scores are exposed. Apply no tuning on this replay.

## Primary standalone comparison

Use penalty 4, signed 16-bit directions and owner responses, row-weighted
locally regularized warm start and the prior approximate-residual recurrence.
The reference is the existing diagonal preconditioner. For the candidate
retain the same encoded diagonal but replace its first 65 entries by the
exact 65 by 65 Gram block for the intercept and binary history features.
Form its Cholesky factor after adding the current penalty. Keep the lexical
diagonal and omit cross-block terms. Do not reduce any head's label count.
Charge an extra framed packet from every remote owner. Pack all 2145 upper
entries in row-count bit width and require exact agreement with the local
integer counts. Include the redundant diagonals in the bill. Disclose
bandwidth, factorization and additional per-step arithmetic.

Cross the two preconditioners with signed 8-bit and 16-bit encodings and
zero versus warm initialization. Each standalone arm reserves the exact
binary32 candidate verification round first. Run as many full remaining
rounds as fit the cap. Include the warm residual request. Report any
infeasible or zero-iteration cases. Verify all reproduced diagonal
penalty-4 coefficient arrays against the prior fit, and all certificates
against precise dyadic owner residuals.

## Reusing a fixed feature matrix

Run a path of three distinct penalties in fixed order 4, 1, 16. All
three receive the same labels. Do not choose a penalty by target loss.

1. Run each penalty independently under C, comparing total to 3C.
2. Reuse the immutable local training rows, interval audit preparation,
   diagonal and structural block, and the initial right hand side for
   zero starts. At changed penalty recompute the local warm coefficients,
   retransmit these coefficients with counts and recompute every root
   preconditioner. Keep precisely the first case's round counts. Require
   equal binary32 models, separately measure time and communication
   saved, and disclose the resulting total relative to C.
3. Since the central solver could keep the raw upload once, enforce C
   across the *entire* cached path as a separate hard comparison.
   Reserve all startup packets and three final verification rounds
   before distributing complete search rounds equally across the three
   penalties. Count all failed allocations and zero-step solves. Report
   accuracy only for feasible paths, with matched denominators.

## Report

Record standalone and repeated costs including retained state, initial
and repeated packets, iteration counts, objective certificates and
distance to each corresponding centralized solution. For each feasible
configuration report held-out task-weighted Brier, strict >.5 changes
and differences from the centralized direct readout. For the primary
standalone block test lower training error and smaller absolute Brier
drift than the prior diagonal method in each panel, the .001 absolute
Brier requirement, and exact threshold agreement. Disclose every failure.
The trials exercise serialized local computations without network latency.
