# Supplemental proof-carrying nonnegative Delta and honest call accounting

Status: DESIGN_ONLY, supplemental to RUNTIME_DESIGN.md SHA256 aad60565e0d03933d9bb928dbee02e910f0ed433073f967b03b15de5378f0fd6. It changes no existing 08/f4 code and authorizes no native/model execution. The mathematical terminal-permutation contract remains unchanged.

## 1. Candidate inference and verifier work are different

Pinned policy.rs::nodes computes NormalizedLaw::endpoint for every enumerated state to build its value-comparison Node. That is verifier work even when the prospective selector would return immediately after a baseline STOP/continuation choice.

A new row therefore needs separate counters:

- candidate_control_predicates and candidate_normalized_gate_calls;
- verifier_endpoint_calls;
- value/Delta/gap DP operations.

Only the candidate's actual extra work belongs in its per-trajectory inference accounting. Full-graph verifier work belongs in validation expense and its stated amortization. Computing a normalized band unconditionally in the verifier and then reporting a virtual lazy call count is not measurement of a lazy inference implementation.

Implementation may reuse a band already evaluated by the actual candidate gate for verification, provided the exact same source-bound band is retained and provenance/counters record one computation serving both purposes. For nonterminal states the candidate gate remains absent; the verifier can still evaluate its own band. This sharing is an explicit execution fact, not an assumed zero-cost estimate.

## 2. Existing interval arithmetic can lose useful sign information

The old generic path forms positive_reward = endpoint_band.scale(2).sub(1), then multiplies by two for a 4↔5 terminal difference. Its exact-cancellation handling can legitimately yield lower zero at a posterior lower bound just above one half. Generic Band::multiply computes all corner products then next_down of the minimum. If the minimum rounded product is zero, it yields -min_subnormal even when the particular operands are known nonnegative.

The accompanying ARITHMETIC_EXAMPLE.json is a zero-model JavaScript binary64 reproduction of the read Rust expressions, not execution of the Rust binary and not construction of a complete realizable checkpoint:

- posterior band words [3fe0000000000001, 3fe0000000000002];
- branch band words [3fe0000000000000, 3fe0000000000001];
- old terminal difference lower = +0;
- old parent product lower = 8000000000000001, negative minimum subnormal;
- stable 4*(P-.5) lower = 3cbffffffffffffe, strictly positive.

Even the stable local expression does not by itself solve a branch band with lower zero: generic multiplication again returns negative minimum subnormal. Such a zero lower endpoint can be a legitimate conservative probability enclosure. The phenomenon is interval precision loss, not a counterexample to the nonnegative-value theorem.

No actual cohort state, native failure, model defect frequency or numerical speedup is inferred from this arithmetic example.

## 3. Separate the structural theorem from strict numeric gain

The peer theorem provides nonnegativity for a closed family under checked premises:

1. original score words are finite, with the admitted legal mask and tie order;
2. baseline 0..3 choices and every continuation successor/charge law are unchanged;
3. changed actions are only 4↔5 and have a source-derived normalized band strictly certifying the new direction;
4. the finite DAG is complete and its normalized branch probabilities are nonnegative.

The new profile may carry a private NonNegativeDeltaBand. It is not a public JSON flag, not deserializable and not a constructor accepting an arbitrary Band plus caller assertion. Its only constructors/operations are:

- KEEP terminal: exact [0,0].
- Certified changed terminal: derive the coupled difference as 4*(P-.5) for 4→5 or 4*(.5-P) for 5→4; retain the private direction/admission witness.
- Identical continuation: weighted sum of already certified child values under authenticated nonnegative normalized branch intervals, after checking identical action, successor semantics and fee cancellation.

A nonnegative interval product may use lower zero when an operand lower is zero or a positive product underflows to zero. For positive representable products, directed lower rounding remains required. Its upper bound is still rounded outward. The nonnegative domain is justified by the construction proof; it is not guessed from the desired result.

The resulting bound may equivalently be intersected with [0,+infinity) only after those premises have been established. This is proof-supported tightening inside the new closed family. The existing generic network/gauge Delta implementation and its no-unproved-sign-clamp rule remain unchanged. No arbitrary policy edit gains this type.

The full independent-value enclosure can still be computed by the existing verifier. Intersecting two certified enclosures is allowed. An empty intersection is an explicit arithmetic/contract failure; do not discard the inconvenient enclosure, substitute a previous baseline or force a PASS.

Underflow or wide branch intervals may erase a strict positive numeric lower bound. In that case report noninferiority as proved by the structural witness while preserving a zero lower gain. The pooled strict mean/declared-cost gate still fails or remains unresolved unless its actual outward lower bound exceeds the unchanged threshold. A proof of Delta>=0 is not proof of strictly positive aggregate gain.

## 4. Registration and evidence

The new operator/source identity must include this closed nonnegative arithmetic profile and its witness construction. Suggested arithmetic profile name: hepta.terminal-permutation.nonnegative-delta.f64.v1. It is distinct from the old full-policy Delta arithmetic. Historical artifacts and source identities remain untouched.

The result should distinguish:

- all_state_structure_and_direction_witness_passed;
- all_state_gross_noninferiority_proved;
- numeric_root_gain_intervals;
- strict_pooled_declared_cost_gate_passed;
- pricing_state (still Unpriced without the separately resolved NDU context).

Witness coverage must equal the same complete State graph used by the native guard. The implementation verifies score multisets and unchanged early-action words itself; it does not accept precomputed external State labels or posterior bounds.

Synthetic source-frozen controls should include the exact half-boundary arithmetic example, nonpoint branches with lower zero, underflow of positive products, KEEP zeros, both certified directions, inconsistent witnesses, empty interval intersections and a positive-cost/zero-gross rejection. These are required future tests, not tests run here. Real checkpoint qualification retains the already proposed single candidate and request budget.

## 5. What this supplement does not change

The same original model, fixed128 development cohort, original mathematical endpoint gate, and structural artifact/restoration boundary remain. No threshold-cache optimization, posterior proxy, raw-law guarantee, new head, new observation, generic1024 exemption or production pointer is introduced. Additional operations and validation costs remain explicitly priced only when actual utility configuration and cost evidence become available.
