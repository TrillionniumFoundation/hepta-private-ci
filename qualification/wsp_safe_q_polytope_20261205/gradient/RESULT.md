# Same-constraint gradient controls for the TRAIN64 safe-action Q compiler

Both predeclared gradient runs and both complete native evaluations finished.
The native evaluation retained both candidates, including their failures. It
performed 64 requests, 128 worlds and 2 × 29,215 states in 18.990124193 seconds;
the independently reconstructed graph checks numbered 2,569,416. No additional
fit, random draw, fresh64 access, production owner call or model adoption was
part of this comparison.

## Actual finite TRAIN results

All gains are relative to the original trained 608e checkpoint, on the same
64 original TRAIN schedules and the same pinned 776d reference law. The
intervals below are numerical certificates for this finite cohort. They are
not confidence intervals for unseen scenarios or realized trading returns.

| Method | Parameter-setting work | Changed Q words | Exact margin violations | Native mean root gain | Negative / unresolved states | Strictly positive / negative roots |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| Safe-action direct compiler | One HiGHS dual-simplex LP, 1.719286 s solver | 79 | 0 | [0.010424404781147208, 0.010424404782317749] | 0 / 0 | 20 / 0 |
| Projected FISTA | 50,000 steps, 84.802897 s | 147 | 58 | [0.0008845141227210857, 0.0008845141246484125] | 101 / 15 | 15 / 5 |
| Projected Adam | 50,000 steps, 80.511154 s | 147 | 74 | [−0.003211849483265999, −0.003211849481357047] | 125 / 11 | 16 / 4 |

The direct candidate changes 1,131 native state actions; FISTA changes 1,144
and Adam 1,250. The gradient candidates choose 51 and 68 actions outside the
baseline-certified safe set, respectively. That count alone is not a proof
that those individual actions are harmful: complete policy evaluation, which
was also performed, establishes the negative-state counts above. FISTA's
positive mean coexists with local deterioration. Both gradient candidates
fail the complete-state retention requirement.

Their independent Fraction mean intervals are respectively
[0.0008845141230120334, 0.0008845141243574628] and
[−0.003211849482926578, −0.0032118494816964585]. Independent negative and
unresolved state counts equal the native counts for both candidates. Every
candidate Q score was reconstructed with the actual 48-product binary64
fold and compared by bits; terminal scores, old features, legal actions,
fees, branches, reference endpoint bands and tie rules were also checked.

## What is matched, and what differs

The controls share the direct compiler's 31,040 action halfspaces, fixed
147-dimensional Q edit domain, original zero-displacement start, frozen
encoder/Belief, infinity displacement bound 16 and L1 displacement bound 128.
They read the sealed constraint packet and qualified features; they never
read the LP solution, candidate or dual. Each method used the final iterate
after its frozen budget, without choosing an earlier checkpoint by return.
Each performed 1,552,000,000 constraint-row gradient evaluations. These are
sparse linear constraint operations, **not** that many whole-model forwards.

The gradient objective is mean squared positive constraint violation. FISTA
uses a proved conservative matrix-norm Lipschitz upper bound and standard
acceleration; Adam uses the fixed learning rate 0.01, betas (0.9, 0.999) and
epsilon 1e−8. The projection intersects the L1 ball and infinity box. The LP
minimizes L1 under hard inequalities, so objective equivalence is not claimed.
This experiment was designed after the direct candidate and its TRAIN
outcome were known; it is a controlled post hoc comparison, not a blind
algorithm benchmark. It does not exclude stronger optimizers, other
hyperparameters, a longer budget, different losses or encoder training.

The final average losses are small (FISTA 1.245825e−9; Adam 2.523923e−10),
but maximum internal violations remain 0.00384501 and 0.00151477. Small
average violation does not supply a uniform safety margin. FISTA's exact
L1 displacement is about 6.270244 and Adam's 17.873494; the direct compiler's
is 6.575149. Smaller displacement alone is also not the retention criterion.

## Costs and preserved failures

The direct compiler's full construction/LP/exact-verification phase took
26.253614 s, including 17.975169 s of baseline/safe-set construction. The
two gradient training phases together, including 8.867849 s of exact
verification, took 174.581733 s. The qualified feature extraction and
17.975169 s constraint construction are shared upstream costs and must not
be charged only to the direct compiler. Native quality checking costs an
additional 17.671415 s for the direct candidate and 18.990124 s for the two
gradient candidates together. The direct candidate's separate full owner
roundtrip adds 8.55276 s. These are observed single runs with no timing
replicates; they do not establish a hardware-independent speedup.

The gradient training source retained two earlier **synthetic control**
failures: a finite-difference point on a hinge boundary and a mistaken Adam
iteration expectation. They did not access these TRAIN inputs and did not
cause a model rerun. The final seven controls passed before real training.
One result-download chunk later encountered a transport failure; only that
read was repeated against the same file version. No scientific execution
was repeated.

## Evidence

- Training plan: `17375b844c994c5f275cca87df849d24d4fc6a148a9c76c427a7021ac5445f87`.
- Training RESULT: `3bc9b4be1273412e0aa722ddfbb9c1efa0b892c9d7eb762cd24c6b0e64f8274e`.
- Native plan: `491c9aa67ecd1a71f2acda8b84f61e3292d9d0633cdc82fdce5e6b406a9badb5`.
- Native RESULT, 688,303 bytes: `e5a9eb2c6a4ad670beec0b123e5cac7ae5d80f9f0cb4e9a31251b9b667111fff`.
- FISTA candidate: `17a5fe8a20528fba46e78f31445f1749ca3f7813ff37c0a4a18e42172d00a3e6`.
- Adam candidate: `78545063eb4f6da86d336ac6ece3d7b9a9b0c6ec417f4679ef0cd98dcb47f53a`.
- Qualified native reader: `136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf`.
- Durable native execution: `rog / 1a243b7a40e-e37d-c863`, succeeded, exit 0,
  complete and durable output. Source, binary and inputs were unchanged.

The complete native requests/responses remain under the read-only evidence
directory `/home/qian-qi/.local/state/wsp-safe-q-gradient-native-20261204-v1`.
The compact bundle contains plans, immutable source, full aggregate/per-world
RESULTs, synthetic controls and execution/readback receipts. Its portable
verifier rechecks these bytes and aggregates; it does not pretend to rerun
the native graph certificate without the separately retained large streams.
