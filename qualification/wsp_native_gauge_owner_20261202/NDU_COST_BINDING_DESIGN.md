# Native weight edits and NDU cost binding — design only

Status: DESIGN_ONLY. This document adds no runtime implementation, model forward,
timing experiment, deployment, selected-model mutation or production authority.
It leaves original08 and the independent native-neutral owner science profiles
unchanged.

## 1. Source identities and the actual unit boundaries

The inspected NDU repository is `TrillionniumFoundation/hepta-private-ci`,
frozen commit `ca038cae022d5371b6ee0a44c333d221d03c002c`. These are source
observations, not evidence that any particular profile is deployed:

| Complete repository path | Relevant contract |
|---|---|
| `codex-rs/hepta-ndu/src/model.rs` | `UtilityProfile` binds `axis_registry_digest` for axis names, directions and units, and `normalization_manifest_digest` for numeric scale and clipping. `ScalarizationProfile` contains an ID and typed Q32 axis weights. Resource and risk ceilings are separate fields. |
| `codex-rs/hepta-ndu/src/evaluator.rs` | `evaluate_candidates_with_policy` validates feasibility, required contributions, complete axis aggregation rules and registered profile inputs. It computes canonical profile/policy digests and returns `NduEvaluationReceiptV2`. A recommendation has no selection/effect authority. |
| `codex-rs/hepta-ndu/src/scoring.rs` | Optional scalarization requires each utility-axis weight in [0,1] and an exact Q32 sum of one. Maximize axes add weighted values; minimize axes subtract. Resource ceilings do not automatically become utility penalties. |
| `codex-rs/hepta-ndu/src/recursive.rs` | `RecursiveUtilityPath` binds a `units_digest`; instant values, terminal value and discount are supplied in Q32. The recurrence applies bounded projection. It does not turn elapsed seconds into utility. |
| `codex-rs/hepta-ndu/src/sngr_graph_shadow.rs` | The synthetic additive graph subtracts declared `compute_cost: f64` from `task_reward + successor_value`. Cost is already expressed in the same additive value domain. This profile is explicitly a shadow and returns DENY_ALL. |
| `codex-rs/hepta-ndu/src/bin/ndu-group-control.rs` | `compute_cost` and `time_cost` are nonnegative raw Q32 utility inputs; their sum becomes negative instant utility. `units_digest` names `hepta.ndu.group-control.normalized-utility.q32.v1`. Separate `work` and `duration` are resource-feasibility quantities. There is no automatic duration-to-utility price. |
| `codex-rs/hepta-ndu/RECURSIVE_UTILITY.md` | Describes independently supplied normalized instant utility and discount, with objective/coefficient/units binding. |
| `docs/modules/utility.ndu/TECHNICAL.md` | Separates inferred benefit, actual additional computation cost, inference time and learning time; source/read-only/shadow composition is distinct from production activation. |

The WSP source `TrillionniumFoundation/hepta-runtime` originally frozen at
`08c930228e141cbe92ed07a985ce25b303ced11d`, path
`src/mcp/weight_confidence_gauge.rs`, explicitly defines its current cost
semantics as all-state gross quality plus a uniform-cohort mean minus a
**declared one-time edit cost**. It separately reports
`inference_cost_independently_calibrated=false` and
`all_state_net_noninferiority_claimed=false`. The new owner keeps these
semantics. Setting `declared_edit_cost=0` does not measure inference overhead,
amortization, electricity, elapsed time, dollars, or an NDU price.

The inspected NDU code provides binding machinery; it does not provide this
4373-word model's active axis registry, normalization manifest, calibration or
selected scalarization profile. Bounded default-branch searches for
`ndu_lambda` and `lambda_cost` found no indexed match. That search result is
not a claim of absence across every branch, workload or deployment.

The parent separately identified pocket's ACT/ESCALATE wrong=3 and escalate=.5
as an auxiliary action-cost configuration. It is not a Call/Put law or a price
for this appended head and is not consumed here.

## 2. The conditional aggregate frontier from existing evidence

Evidence: original08 actual native128 qualification, result SHA
`471b2a45d91328af45422b6affbd69a4c4c5da7272258ebc37d0f1c3e5ab3be4`,
and original normalized roundtrip stdout SHA
`36ce5e6123b1b105e359657b5553bbe893736a131e31750a691cb59968320102`.
It covers 59,256 states in 128 disclosed development worlds, with 452 changes
between terminal directions and zero changes to STOP/continuation structure.
All checked states have a certified gross nonnegative difference. There are
125 exact-zero root gains, including all64 IID roots.

Use the **reported enclosing** normalized mean interval:

```
G_L = 0.004184915088795463
G_U = 0.00418491508885117
tau = 2^-20
```

The result's independently recomputed tighter Fraction means are evidence
checks, not a replacement for the runtime's enclosing reported bounds.

For a root i, let N_i be the number of candidate decision evaluations under
the same frozen normalized probability law. The native trace says the current
candidate evaluates one appended head at each decision. Absorbing post-action
states are not evaluated. The horizon gives 1 <= N_i <= 7 on every trajectory.

Because baseline and candidate use the same continuation action throughout
the complete graph, their common-body visit counts agree. Changing between
the two absorbing terminal directions does not change future visits.
Accordingly common-body cost cancels for this fixed cohort. This conclusion
depends on that observed structure invariant and must be rechecked for a
candidate that changes continuation.

For nonnegative extra utility cost kappa per evaluated appended head, and a
nonnegative one-time edit/search/validation cost c allocated to the declared
evaluation horizon, the scalar additive comparison is

```
aggregate net gain = mean gross gain - kappa * E[N] - c
1 <= E[N] <= 7
sufficient: G_L - kappa * E[N] - c > tau
conservative sufficient: G_L - 7*kappa - c > tau
possible only if: G_U - kappa - c > tau
```

This is a **conditional additive-cost frontier**. It becomes an NDU
scalarization only after the units, normalization, weights, context and cost
observations are authenticated. For c=0 as a declared scenario, the conservative
threshold is approximately 0.000597708773497008 utility per added-head decision.
The exact rational and downward-rounded bound are retained in FRONTIER.json.
No timing measurement or utility conversion is inferred by this calculation.

If the finite evaluation lifetime is K episodes and a supported total edit
cost is C_edit in the same utility system, an amortization rule may define
c=C_edit/K. K and the cost-to-utility mapping must be frozen independently of
the observed reward; neither is supplied by the present experiment.

The all-state net claim is stronger and fails immediately when kappa>0 at
any exact-zero-gross root: N_i>=1 makes its added cost positive. This does
**not** refute positive aggregate NDU improvement on a fixed distribution.
The report must keep these two claims separate.

No normalized expected-visit point estimate is claimed. Existing per-world
raw-table weighted occupancies are not probabilities. Computing a sharper
E[N] requires the same normalized T/C and completion law as the native
implementation, using the already captured actions. Mechanically normalizing
the old raw graph's outgoing rows is not a qualified substitute. No new encoder
forward, timing benchmark or128 replay is necessary to state the [1,7] bound.

## 3. Proposed receipt extension

Use a new, independent versioned envelope. Do not change the current08 or owner
request/result schemas in place. A proposed schema is
`hepta.weight.ndu-binding-receipt.v1`, initially with no activation authority.

The envelope should bind:

1. The WSP context: original/base/neutral/candidate full-container SHA256,
   checkpoint JSON hashes, implementation and source identities, request digest,
   semantic profile, normalized-law digest, cohort/trace digest, fixed candidate
   set and the exact quality interval being consumed.
2. The objective context: objective digest, generation, NDU owner/implementation,
   canonical utility-profile digest, axis-registry digest and normalization-
   manifest digest. Pin the full resolved registry/normalization contents,
   including physical and utility units and any clipping or nonlinearity.
3. The evaluation policy: canonical EvaluationPolicy digest and algorithm
   identity. The current Rust struct is named EvaluationPolicyV1 while its
   non-deteriorating tolerant-dominance digest domain is v2; a schema label alone
   is insufficient.
4. The optional ScalarizationProfile: actual profile ID and Q32 weights plus the
   canonical digest computed by the existing NDU owner. Missing scalarization
   means the existing Pareto/slow-path behavior; it does not authorize an
   invented lambda. A resource ceiling is not implicitly a scalar cost weight.
5. Cost evidence with an explicit tagged state, never an implicit zero:
   `Unpriced`, `DeclaredScenario`, `CalibratedInterval`, or
   `ProvenZeroUnderRegisteredPricing`. Separate per-inference overhead,
   one-time edit/search/validation expense, amortization and physical resource
   feasibility. Each calibrated interval needs its observer, host/binary,
   compiler/profile, workload, unit, sampling scope and provenance digest.
6. Accounting and arithmetic: whether quality is gross or has already absorbed
   a named cost, the exact one-time-versus-per-visit convention, expected-visit
   bounds, amortization rule, F64-to-Q32 conversion profile and its conservative
   uncertainty. Do not subtract declared edit cost a second time in a separate
   utility cost axis.
7. The result: the actual NduEvaluationReceiptV2 digest, recommendation/disposition,
   normalization and calibration verification status, conditional frontier if
   unpriced, and separate booleans for gross value, aggregate net value and
   all-state net value. It must never reinterpret a conditional frontier as a
   measured global-optimality certificate.

Suitable status distinctions are UNPRICED, CONDITIONAL_AGGREGATE_FRONTIER,
PROFILE_BOUND_COMPARISON_QUALIFIED, PARETO_INCOMPARABLE, REJECTED and
BINDING_OR_CALIBRATION_INVALID. PROFILE_BOUND_COMPARISON_QUALIFIED concerns a
declared finite candidate set and fixed context. It does not mean global
optimization over every possible weight vector.

An explicit zero utility price can be a registered preference, while resource
ceilings remain enforced. That is different from asserting zero physical
overhead. A missing calibration or profile must not default to this state.

## 4. Composition boundary and arithmetic

The existing NDU owner should compute its own canonical digests and execute
`evaluate_candidates_with_policy`; HeptaRuntime should not reproduce the
private evaluator with an unrelated serialization or treat caller-supplied
hash strings as authenticated profiles. A typed adapter in the existing
Control/NDU composition can consume WSP's source-bound, immutable evidence,
produce owner-observed UtilityContributions and return the NDU receipt.
Required organs and an abstain/baseline candidate remain mandatory.

A resource measurement becomes a utility cost only through the resolved
normalization and preference rule. With two *linear* utility axes one may
derive an effective cost-to-quality ratio from their weights and scales.
Clipping or nonlinear normalization can invalidate a single constant lambda;
in that case use the actual bound profile rather than the scalar frontier.

The WSP certificate uses F64 intervals, while deterministic NDU uses Q32.
The bridge must not round an uncertain lower gain upward into success.
For monotone affine projections, convert lower bounds downward and upper bounds
upward using exact rationals and account for signed Q32 ties-to-even arithmetic.
Reject overflow and unsupported clipping/normalization. Evaluate the candidate
conservatively against the baseline, and preserve the quantization allowance
in the receipt. The current approximately 1e-14 numeric interval width is
smaller than a Q32 unit; it cannot be copied into Q32 without explicit conversion.

A gross semantic PASS may coexist with UNPRICED or a rejected NDU comparison.
NDU recommendations do not own file writes or active-model selection. Existing
native owner operations create a neutral container, publish a candidate and
construct an exact inverse. Active production-model-pointer switching,
post-activation monitoring and process-crash compensation remain distinct
integration obligations and are not supplied by this design.

## 5. Minimal future controls

Before an implementation claims the new profile, it should check profile,
normalization, calibration, generation and model-identity drift; missing
inference price with declared edit cost zero; unit mismatch; double-counted
cost; Q32 boundaries/overflow/clipping; Pareto ties and missing scalarization;
and a zero-gross-root positive-cost counterexample alongside a positive
aggregate scenario. These are proposed controls, not tests executed here.

No new dependency, public tool, runtime request, calibration or gate relaxation
is introduced by this document.
