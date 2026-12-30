# R17 norm bridge: frozen fixed-snapshot protocol

Date: 2026-12-14 (America/New_York). Written before calculating acceptance
counts for the norm-only bounds. This is a communication-evidence derivation
and an exact count on a known development snapshot. It is not a new
held-out/generalization, elapsed-time, bandwidth or distributed-security test.
The frozen fast/direct implementations remain unchanged.

## Fixed input and state binding

Use native_handoff.json SHA256
`5914f4f4d11c019ca14b2c063eed4b3274371bfd0e13b57e97f346ffe9a3dbac`:
62-by-27 Q24 coefficients, bias last, ridge 16, and all its 256 queries,
including the fixed 254 source rows and both binary corners. Do not refit,
rescale, clip, filter or replace queries. The source dataset SHA256 is
`118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9`.

Rebuild the validated exact Gram G and RHS T from all 15,607 pinned samples.
Verify their hashes, sample-ID hash, feature/action order, coefficient matrix
and expected integer logits against the handoff. Let `D=2^24`, `lambda=16`
and `R=GQ-DT`. Locally recompute every column norm `u_j=sum_i R_ij^2` with
Python integers. Bind norm descriptors to G/T/Q, ridge, denominator, source
sample set, dataset, feature schema and a common snapshot digest. Bind each
query result to its exact input and snapshot. Never trust a remote norm or
score merely because it has the expected shape or a self-reported hash.

## Three exact acceptance rules

For candidate first-argmax a, competitor b, positive gap m and
`h=||x||^2`, compare:

1. Existing exact-difference bound:
   `m^2 lambda^2 > h ||R_a-R_b||^2`.
2. Shared two-norm bound:
   `m^2 lambda^2 > 2h(u_a+u_b)`.
3. Tighter triangle bound without square roots. Set
   `k=m^2 lambda^2-h(u_a+u_b)`. Require
   `k>0` and `k^2 > 4h^2 u_a u_b`.

All inequalities are strict, computed with Python integers. Reject equality
in strict-dominance branches. Handle zero RHS and first-index ties separately.
For a zero gap, norm-only evidence proves the tie only if `h(u_a+u_b)=0`
and a precedes b. Exact difference may prove additional ties from equal,
nonzero residual columns. A zero-RHS override is derived from verified T,
not an untrusted asserted flag. The fixed snapshot need not exercise every
special case, so add only small named algebraic boundary probes for them.

Require the inclusion `two_norm_accept <= triangle_accept <= exact_accept`
for every pair and complete query. Compare the exact rule with the unchanged
R16 witness and all already-validated native logits/argmax outputs. Report
all three counts, row identities, the coarser-bound losses, strict-equality
cases, and the exact-fallback hybrid. An available exact fallback must recover
the original acceptance/refusal set; without it, coverage may decrease.

## Communication and arithmetic scope

Split action columns exactly as the native 16+11 heads. Store each norm as a
fixed unsigned 128-bit little-endian value, justified by the admitted residual
bound, and publish its digest plus the common state bindings. Compare raw
norm-payload bytes to raw int64 residual-matrix bytes. Keep metadata,
verification proofs, transport and cache invalidation outside that payload
ratio rather than pretending they have no cost. No network timing is run.

The twice-squared triangle predicate may require more than 128 bits in the
full general numerical profile. Record actual intermediate bit lengths and
use Python integers regardless. Do not infer a native arithmetic implementation
or an untrusted cross-cell verification boundary from numerical acceptance.
Only cells sharing the same feature space, exact G/T state definition,
regularization, scale and snapshot can use this action-column argument.
