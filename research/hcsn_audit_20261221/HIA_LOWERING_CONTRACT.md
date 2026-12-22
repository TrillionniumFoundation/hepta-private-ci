# HIA integration: verified capabilities and the next concrete contract

Date: 2026-12-21, America/New_York. This document specifies a research
integration target. It does not record a new HIA HCSN execution. The native
experiments in this turn ran Rust/f64 on the desktop CPU.

## 1. Capabilities actually inspected

The hepta-runtime source snapshot inspected here is
**`8c85d93bc17ea59197937ffb49807dc5be1a589a`**.

| Source at the audited runtime commit | What the retained evidence establishes | Scope |
|---|---|---|
| `experiments/weight/hia_newlp_f64_native_20261221_0b80/README_ZH.md` | The research schema `hepta.hia.program.fp64_words_research.v1` lowers u64-encoded f64 add/multiply with round-to-nearest-even to x86 SSE2, saves/restores MXCSR, and preserves the tested result words. The record contains 177 worlds, 76,984 states and 461,904 Q words. | A specialized numerical path. The candidate's quality gate was rejected. This is not a qualified exp/expm1/erfc HCSN kernel or a general new language-schema release. |
| `experiments/weight/hia_live_admission_gate_20261221_0b80/README.md` | A formal v8 integer admission core has 128 native and 128 VM observations with no mismatch. The actual proposed candidate is rejected on the recorded schema/ABI, regression and objective-accounting checks. | Admission arithmetic is distinct from execution of the full model. A successful gate implementation can correctly reject a candidate. |
| `hia/authoring/current_hia_catalog_v1/README.md` | The repository distinguishes catalog acceptance from actual native Worker dispatch. | An accepted catalog entry does not establish numerical execution. |

The links for these sources are relative to
[hepta-runtime at the exact audited commit](https://github.com/TrillionniumFoundation/hepta-runtime/tree/8c85d93bc17ea59197937ffb49807dc5be1a589a).
The source identity is a point-in-time observation, not a claim about later
commits. Existing HX-wire research also records Q27 channel/arithmetic work
and a small HIA inner loop; see the pinned HX comparison report. Those are
prior observations, not newly rerun measurements.

The live `hia_describe` manifest call returned a v8 catalog identity, but reading
its artifact resolved to an older original job whose state was unknown. No
replacement job was allocated to manufacture a successful result. This turn
therefore has no confirmed new end-to-end HIA HCSN numerical execution.

## 2. Numerical operations that need an explicit contract

The following are proposed compiler/runtime operations, not claims that these
names already exist in the current registry.

| Operation | Inputs and outputs | Required equivalence |
|---|---|---|
| Financial value channels | Nine admitted physical coefficients and log safety margin; five values and a 5-by-10 Jacobian | Original financial model and its one-sided boundary-risk convention; stable equity double zero |
| QVI phase observations | One cell's boundary, active law and remaining-age law; Call/Risk pair | Retained HCSNQ001 frozen-field arithmetic and normalization |
| QVI law step | 8 boundaries, 8×40 active masses, 8×8 age masses, 8 escape masses and 8 velocities | Moving-frame drift, new-boundary B3 reset, exact FIFO convention and both absorbing ends |
| Network forward | Model identity, `[T,5]` physical input schedule and initial state | Eight mean/final boundary features, ten logits, event totals and declared trace policy |
| JVP / VJP | An immutable forward identity plus parameter/input tangent or output cotangent | The complete transport, observation, reset, initial-deposit and cross-cell derivatives |
| Internal coefficient patch | Parent model identity and 32 allowed upper-cell coordinates | Exact frozen-coordinate preservation, finite values and positive effective gains |

The 400-dimensional law state is not reducible to a boundary scalar without a
new approximation: one cell has 1 boundary + 40 active + 8 age + 1 escape value.
Only the boundary message is transmitted between cells. A compiler must retain
the internal law needed to produce it.

## 3. Arithmetic qualification

An f64 profile must define rounding mode, FMA policy, transcendental functions,
reduction order, denormal handling and the interpretation of rejection paths.
The existing native f64 add/multiply evidence does not cover the exp, expm1,
log/log1p and normal-CDF/erfc operations used by all proposed operators.

Near the financial boundary, equity vanishes quadratically. Evaluating two
large terms and subtracting them is a poor lowering choice. The current direct
Green quadrature and the earlier Taylor/C2 implementation provide explicit
stable candidates and independent high-precision references. Risk's true
one-sided slope must be preserved; replacing it with zero to imitate equity
smooth pasting changes the model.

For the QVI model, a fixed grid permits shared Call/Risk spatial coefficients
and remaining-age discounts. The original Rust forward already caches these
fields. HIA can preserve this optimization and fuse the surrounding array
operations; a measured comparison is needed before claiming an additional
speed advantage. The inverse-force prototype's public phase-observation calls
currently rebuild the fields, which must be included in its measured cost.

If Q-format or polynomial approximations are used, they define a separate
numeric profile. Qualification must include values, JVP/VJP, fitted trajectories
and final decisions after casting, with source/checkpoint identities fixed.
Agreement of individual scalar operators alone is insufficient for a coupled
feedback network.

## 4. Invariants that can be enforced cheaply

For the current physical constants, boundary speed is bounded by .6, all active
transition rates are nonnegative, the largest outgoing step probability is
.60625 and each boundary update is a convex combination. Reset support remains
inside the active grid. These structural facts can be checked once for a fixed
profile and then preserved by the generated step.

The executable should additionally check finite values, valid array extents,
total active+age+escape mass within the declared tolerance, and the identity of
the forward trace reused for differentiation. A parameter or input change
invalidates that trace. This is a concrete use for HIA's typed memory and
explicit ownership rather than a reason to change the learning objective.

An edit is an immutable child of a particular model snapshot. Its acceptance
depends on the declared fit/selection data, exact numerical profile, all
candidate costs and fresh free-rollout evaluation. A failed candidate leaves
the parent available. Replaying a sequence of accepted edits requires the
same parents, input roles, arithmetic and selection rules; subtracting an old
delta from a later independently modified model does not generally replay the
same computation.

## 5. Qualification sequence and success criteria

1. Add the exact operation and numeric-profile definitions to the shared
   registry, with an admission path that can reject unsupported profiles.
2. Lower the retained Rust scalar/array semantics without changing the model,
   data preprocessing, boundary convention or objective.
3. Replay the saved financial and QVI observations, including near-boundary,
   B3-knot, reset, probability and derivative cases. Preserve any failure.
4. Run the already frozen training/editing protocols using the same checkpoints
   and compare every update, frozen coordinate, prediction and objective.
5. Measure full routes, including forward work, all rejected candidates,
   transfers, compile cost and any intermediate host execution. Compare equal
   task quality; do not substitute kernel-only timings for training time.

HIA can make the operators reproducible, their memory behavior explicit, and
the verified arithmetic efficiently executable. Whether the Call/Risk network
learns better, whether internal editing beats BP, and whether the model scales
to a multimodal foundation model remain empirical and mathematical questions
about the model and learning procedure.
