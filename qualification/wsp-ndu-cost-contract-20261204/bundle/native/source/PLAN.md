# Native finite cost-only Q32 policy gate

## Gap and evidence already known

The current reference-law native owner checks linear policy value on complete
causal states. It does not check the augmented accumulated-cost domain required
by the cost-only clipped Q32 NDU contract. This module closes that evaluator gap;
it does not claim unrestricted NDU, external market-law validity or a new model.

The existing results in PR 8012 and PR 8016 are known before this work. In the
two disclosed schedules, the joint model loses to B49 at 2 states / 10 cost
contexts under the stored normalized law and 5 / 34 under the fixed reference
law. The identical 11-word v1 candidate fixes the former but retains 3 / 24
reference-law failures. The LP and FISTA v1 artifacts already exist and are
reproductions, not new discoveries. These failures are mandatory negative
controls, not fresh held-out tests. No candidate fitting or new schedule draw
is part of this implementation qualification.

## Contract

- Fixed 85/48/4 fit53 networks; unchanged physical fields. Models and schedules
  are SHA-bound and internally replayed by the existing native core. No caller
  state graph, hidden feature, score vector or acceptance claim is admitted.
- Two separately labeled laws: exact row-normalized stored learned T/C words,
  or the previously pinned independent normalized stored-F64 reference packet.
- The terminal reward is -1, 0 or +1. Fees are nonnegative represented F64 edge
  words in [0,1], converted separately to unsigned Q32 by exact bit decoding and
  round-to-nearest, ties-to-even. Unit discount; no other reward terms.
- At any state and cumulative Q32 cost C, utility is max(-1, reward-C/2^32).
  The domain starts at EVERY (native state,0), then closes under EVERY legal
  continuation and its per-edge Q32 fee. Root reachability never removes a row.
- Exact integer cost addition and increasing native tick establish a DAG and
  prevent overflow. Max 6 steps, 6*2^32 cumulative cost. Hard caps: 65,536 cost
  contexts per world, 262,144 per request; native state caps are unchanged.
- Compare the full candidate and baseline policies. Native outward F64 interval
  arithmetic encloses values; same-action coupled differences preserve exact
  cancellation. Intersect independent and coupled difference enclosures. Never
  clamp an uncertain policy difference to zero.
- Accept only when all augmented differences have lower bound >=0 and uniform
  mean root gain minus the declared edit cost has lower bound strictly greater
  than the declared nonnegative minimum gain. Complete the supplied cohort even
  after a negative world. Missing rows, cap exhaustion, invalid fees, arithmetic
  inconsistency or deadline exhaustion fail closed. Declared edit cost is not a
  calibrated compute price.

## Qualification frozen before execution

Use the two existing public schedules only. Compare against the fixed B49 model:
identity, joint LP, v1 LP, v1 FISTA. Execute both laws, eight read-only native
calls. Also compare true-training-final identity and true-training-final to joint
under the fixed reference, two more calls. No optimizer or new model execution
outside this fixed ten-call matrix is authorized by this protocol. Unit tests
and source build checks are separate implementation checks.

Inspect all native score/argmax, state, fee and probability bytes. Independently
reconstruct exact Q32 conversion and the full closure in standard-library Python,
then evaluate exact Fraction intervals using simplex-box vertex enumeration.
Every exact value and coupled difference must lie within the Rust result. Verify
the known negative controls and both identity cases. Retain all failures and
revisions; a numerical error requires a new source identity and explicit rerun,
not selective omission of failing rows.

Use an isolated HeptaRuntime ROG task and the existing locked Rust dependencies.
This is a small CPU evaluator implementation; no Colab/Kaggle allocation or
training is needed. The module is separate from the other agent's active owner
files. Integration into the durable owner requires a new profile, source binding,
actual artifact qualification and the owner's failure/recovery checks; standalone
reader success alone is not an integrated owner claim.
