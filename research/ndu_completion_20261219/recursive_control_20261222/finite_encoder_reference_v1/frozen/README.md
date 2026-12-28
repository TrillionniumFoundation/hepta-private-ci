# Finite encoder / recursive NDU reference v1

Status: source-only. No scientific entry, H, Rust, model, or sampling run has occurred.

The six JavaScript files implement a fixed finite public-history model, a separately
implemented latent dynamic program, true-law policy evaluation, and one bounded
comparison entry. The model and independent N1 action tables are frozen before
execution. This is a reference for state sufficiency, not a trained encoder.

## Files and entry

- `source/RUN_ONCE.js` constructs a consumed-once closure.
- The other five source files are passed by basename as a string map.
- `FIXED_INPUTS.json` and `FIXED_TRUTH.json` are immutable inputs.
- `THEOREM_AND_HAND_TRUTH_ZH.md` contains the model, proof and hand calculations.
- `EXECUTION_CONTRACT_ZH.md` specifies review, one invocation and failure capture.
- `SOURCE_FREEZE.json`, `STATIC_CHECKS.json`, `REQUEST.json` and
  `MANIFEST.json` bind the exact source and its pre-execution status.

Root must verify all pins and review the complete source before invoking the
entry. A syntax-only Function construction is not a numerical run.
No actual result is included in this source bundle.

## Scope

The 16 roots cover N=0,1,2,3, both fixed duration scenes and public x=0,1.
Every reachable full history retains action/result order and nuisance observations.
All legal actions and all four branches are enumerated. Online state updates and
complete pushed kernels are checked at every such history.

The context-blind planner uses a declared averaged nominal model; it is not a
Bayesian posterior. The latency-blind planner changes its planning exponent only.
Both policies are evaluated under each original true law. The fixed 1/1024
probability perturbation is evaluated without requiring a positive observed loss.

Only future actual counts and exact values may be called results. The hand-derived
3,536-history total, N1 fractions and regret values remain pre-execution truths
until the unique entry checks them. No conclusion about natural modality models,
training convergence, production readiness or real hardware follows.

Suggested repository directory:
`research/ndu_completion_20261219/recursive_control_20261222/finite_encoder_reference_v1`.

All individual members are below 512 KiB. Root should split ordinary commits by
actual changed line count, keeping every commit below 500 lines; no ref is changed
by this immutable source delivery.
