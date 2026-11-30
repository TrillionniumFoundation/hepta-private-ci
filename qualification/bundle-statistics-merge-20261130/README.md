# Merge into the original frozen Circuit bundle

This stage builds on `circuit_router_merge.py` and keeps all original bundle,
model-loading, prediction and append modules unchanged. It closes the engineering
gap between mergeable numerical state and the retained bundle API.

## Entry and checks

`merge_bundle_states(state_paths, expected_state_digests, materials, out,
runtime_artifacts_root=None)` reads two to 32 independently pinned retained
`ROUTER_STATE.json` files. It uses the original absolute-path, regular-file,
`O_NOFOLLOW`, nonblocking and 8 MiB per-state custody checks. The combined
canonical source budget remains 16 MiB and the cumulative row cap is 4,096.

All sources must have identical model manifests, runtime declarations, objective,
graph order and budgets. The original model/runtime byte checks run against the
actual local materials. Bundle identity, router weights, inner incremental state,
record order and task IDs must agree. The common-coordinate router merge then
combines disjoint sufficient statistics without constructing a `LocalCells`
backend. Training token-input bindings follow the actual merged record order.

The result is an ordinary `BUNDLE.json` plus an exact original-schema
`ROUTER_STATE.json` and `RESUME.json`. Both original single-parent fields remain
`None`; multi-parent custody appears explicitly in bundle fields and a separate
`BUNDLE_MERGE_PLAN.json`. The unmodified original Predictor and ordinary or
runtime-bound append entry can consume the result. No arbitrary first source is
represented as the only parent.

## Validation

Seven new bundle tests passed on their first run (0.640 seconds). They exercise
the original Predictor and both ordinary and runtime-bound append, centralized
numerical agreement, source immutability, canonical arrival order, token-binding
alignment, independent pins, three-way identity mismatch, different valid epochs,
parent replay, malformed lineage, symlinks and existing output custody. Every
merge invocation makes `LocalCells` construction raise immediately if attempted.

Two representative original append tests then passed (0.243 seconds), including
runtime-bound restore and cold prediction. These checks use an explicitly
scripted provider with retained original model files. They establish format and
numerical compatibility, not neural generalization or real-user learning.

`just fmt`, `just fmt --check` and `git diff --check` passed. Exact executed and
formatted Python ASTs agree; the execution archive preserves the tested bytes.
Tests were not rerun after final formatting, and the published head still needs
the repository's normal CI. Real tensor execution is reported separately with
its own runtime and complete process-cost scope.

## Cost and authority boundary

The report distinguishes inherited search costs from zero marginal search calls.
It records canonical bytes actually read, including repeated runtime manifests.
Those bytes are not a WAN measurement. Material hashing can dominate the tiny
matrix solve and is included in bundle-merge timing. The caller must measure its
process, transport and final publication; `full_system_cost_known` stays false.

Pinned files are not a producer signature or proof of consent. This operation
does not authenticate historical examples, establish privacy or Byzantine
robustness, change Cell parameters, adopt a model, authorize FinalUse or pay a
reward. Existing schema acceptance is an engineering compatibility claim only.

```sh
PYTHONPATH=scripts python -m unittest cell_experiments.online_v4.test_circuit_bundle_merge -v
```
