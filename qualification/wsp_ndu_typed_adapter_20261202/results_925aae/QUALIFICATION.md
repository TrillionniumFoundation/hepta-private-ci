# Typed WSP to NDU adapter qualification

## Result

The frozen Rust adapter at `925aae6c040e75eaee5a1c94e6e71c9c7b73192b` passed the repository's control-plane qualification workflow. All **150 tests passed, 0 skipped**, including **23 new WSP tests**. The tests call the existing `evaluate_prepared_plan_with_ndu` implementation with synthetic, explicitly registered qualification fixtures. This establishes the adapter's implemented numerical and contract behavior; it does not establish deployment pricing or a live model-serving connection.

Repository: TrillionniumFoundation/hepta-private-ci.
Branch: feature/wsp-ndu-typed-adapter-20261202-3fa.
Source tree: 1b38681cba7e34a98e93309bcf7e9390ee84a80b.
Base before this adapter: ca038cae022d5371b6ee0a44c333d221d03c002c.
Official run: https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46849897714
Official job: 143351620300, completed/success.
Run attempt: 1. Completed: 2026-12-02T09:36:49Z (UTC).
Official artifact: 15589089630, 13,240 bytes, SHA-256 a7e8f88e7e2d1d68142df3184835675d1c66d3d3d99ee1b175aaf56eb092a192.

## What was implemented

The new modules live in `codex-rs/hepta-control-plane/src/`: `wsp_evidence.rs`, `wsp_fixed.rs`, `wsp_context.rs`, `wsp_pricing.rs`, and `planner_weight.rs`, with sibling tests and explicit exports in `lib.rs`. No dependency, lockfile, live configuration, transaction, or model weights were changed by the adapter.

Evidence admission consumes a bounded canonical binary record through a host-selected immutable source port. It preserves exact F64 interval words and binds 20 independent semantic, source, executable, environment, model/container, artifact, experiment, transition, cohort, mask, state, input and action identities. A structural program may not be relabeled as a parameter edit. Hashes and Rust trait implementations do not authenticate arbitrary callers: the real host must select and implement the registered source ports. That host integration remains separate.

F64 endpoints are decoded as exact binary rationals and converted outward into signed Q32 endpoints. The conversion handles signed zero, subnormal values, values adjacent to representable boundaries and signed overflow without floating-point multiplication or saturating casts. Affine transformations and positive-integer amortization use checked integer intermediates with directed rounding. This conversion is deliberately separate from the existing NDU scalarizer's nearest/ties-to-even Q32 multiplication.

The utility resolver reads the complete registered UtilityProfile, EvaluationPolicy, optional ScalarizationProfile, axis registry, normalization records and pricing contents. Unit names, directions, registry and normalization digests, owner scope, generation, frontier and expiry are retained. The initial interval composition supports additive owner aggregation and proved affine normalization. Relative-quality normalization requires explicit common-baseline cancellation evidence; it cannot provide missing absolute utility, risk or resource observations.

Physical work and utility prices remain different data. Inference, dispatch and amortized one-time costs require explicit accounting entries, nonnegative observed quantities and registered prices. Declared scenarios, calibrated prices and registered zero prices remain distinct. Existing economic charges cannot silently be charged again. Risk and resource values use absolute conservative upper bounds, including the baseline's nonzero resource observations.

The planner supplies exactly two prepared candidates: the baseline and one independently qualified WSP candidate. It preserves the existing NDU evaluation and feasible-plan receipts, Pareto incomparability and scalarization ties. Effect authority is absent. The receipt explicitly leaves all-state net noninferiority and global weight-space optimality unestablished.

## Verification

The exact source passed lockfile verification, NDU caller policy checks, repository `just fmt`, scoped `just fix`, and `just test --locked -p codex-hepta-control-plane --retries 0 --test-threads 2`. Both the automatic fix diff and final tracked-source diff are empty. The repository's test wrapper supplies `--no-fail-fast`; the workflow no longer duplicates it.

The 23 added tests cover 12 planner cases, 5 evidence-admission cases and 6 numerical cases. They include:

- A conservative positive-net candidate selected through the actual NDU function, with no effect authority.
- Missing context, missing registered pricing or missing observed work returning **Unpriced**, despite `declared_edit_cost = 0`.
- A zero-gross-gain case with positive incremental work selecting the baseline.
- Exact Pareto incomparability and a scalarization tie remaining unresolved instead of inventing an optimum.
- Absolute resource upper bounds causing the actual NDU to reject a candidate.
- Rejection of expired or rebound scopes, omitted owners, duplicate accounting, altered evidence pins and unsupported normalization.
- Exact rational interval arithmetic and overflow boundaries, including the actual frozen gauge interval mapping to Q32 raw endpoints **[17,974,073, 17,974,074]**.

The 150-test run covers the owning control-plane crate; it is not a claim that every crate in the private workspace was tested. No neural model, training step, new world or private checkpoint forward was run by this qualification.

## Retained first-attempt failure

The first source `d0f5e541a727d388832ed318422396e072f31342`, run 46842718209, completed compilation, formatting and scoped fix checks, then failed before executing any test case because the workflow and the repository wrapper both supplied `--no-fail-fast`. The official 822-byte failure artifact remains at `../CI_V1_FAILURE_OFFICIAL.zip`, SHA-256 791cb70447af85f1165f71b47e281417fa5649b6016f561fbb3c5eea7cbf413f. This failure is retained and is not counted as a model result.

The successful revision removes only that duplicate option, bounds checkout history, and renames interval methods to `checked_add` and `checked_sub` without changing their arithmetic. It was separately formatted, frozen and validated.

## Remaining empirical boundary

An independent review also identified a specific host-integration requirement: this revision's evidence record does not itself carry and compare an explicit quality measurement kind/unit/axis mapping. Its semantic-profile pin and immutable host source contract must currently supply that interpretation. The next typed binding must explicitly distinguish gross policy-value delta from absolute quality, raw from normalized transition law, root-mean aggregation from all-state claims, the source unit/target axis, and the full normalization contract. The 150 synthetic tests do not establish that missing deployment mapping.

There is still no authenticated deployment UtilityProfile and calibrated inference/dispatch cost for the actual Hepta Neuron policy. No price coefficient is inferred from wall time or from a declared zero edit cost. Actual deployment evidence therefore remains **Unpriced** until those registered observations exist.

The previously proved gross all-state noninferiority and positive pooled gain cannot imply all-state net noninferiority when zero-gain trajectories incur positive extra cost. Conditional aggregate frontiers remain useful; they must retain their utility units, distribution, observed expected work and amortization assumptions.

This adapter performs a read-only two-candidate comparison. It does not activate a production model, change a serving pointer, transact, or demonstrate production rollback. Candidate and restoration artifact qualification is a separate, already tracked research result.
