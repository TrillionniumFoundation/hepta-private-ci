# Fixed-law root utility and multimodal generation audit

This research packet is based on main
`8ff72549f6972c29fa4466e1b77be918ad353b83` and the frozen continuation source
`ab86a98df6613e5dddca9e1b0479612c4f3a9d2b`. It keeps the existing
mean-conditional training objective intact and implements the separate
ex-ante entropic objective for a fixed initial context distribution.

## Completed components

- [Native root aggregation contract](../../../codex-rs/hepta-bellman-operator/ROOT_ENTROPIC.md):
  complete context coverage, shared risk/return contract, fixed-law sensitivities,
  cooperative cancellation, and explicit numerical range rejection.
- [Native validation](validation/root_entropic_validation.json): 72 crate tests
  passed, followed by scoped fix and formatting; no tests were rerun after those
  stages. Output remains a floating-point point estimate with no population or
  numerical enclosure and no activation authority.
- [Finite-support uniform theory](UNIFORM_FINITE_SUPPORT_ZH.md): a sharp TV-to-CE
  modulus, a simultaneous finite-support event allowing data-dependent
  continuations, and explicit shared-actor implementation error.
- [Unified model](MODEL_ZH.md): input state, generation dynamics, formation,
  resources, stopping, recursive utility and complete gradient boundaries.
- [Finite mathematical checks](uniform_finite_support_verification.json): exact
  rational TV enumeration, finite continuation checks, sharpness examples,
  shared-actor evaluation, and a sample-reuse counterexample. These are not
  natural-model training or statistical coverage experiments.
- [Formatter defect validation](validation/format_scope_validation.json):
  JSON evidence no longer goes to buildifier; both formatting scopes retain
  Starlark source variants. All 33 scope tests passed and locked formatting
  left the source unchanged.

Run the finite mathematical checks with the Python standard library:

```bash
python3 experiments/multimodal_output_portfolio/root_pooled_20261223/verify_uniform_finite_support.py --output /tmp/hepta-root-uniform-check.json
```

The script is intended for its declared finite cases, not as a general
floating-point confidence-bound implementation. Its output does not activate
the native `population_error_bound` field.

## Actual-model comparison

A separately frozen comparison uses the existing real model, eight reused
training contexts, one live initial graph and two independent prescribed
updates. It compares mean-conditional and root-pooled objectives through both
the differentiable proxy and the original integer policy/serialized codec.
Results are published only after execution and complete collection. No held-out
generalization, best-arm selection or production adoption is implied.

Private original media, embeddings and complete parameter arrays stay in the
authorized private execution workspace. This public packet contains source,
aggregate findings and sanitized observations. Referenced old experiments
retain their original identities and conclusions.
