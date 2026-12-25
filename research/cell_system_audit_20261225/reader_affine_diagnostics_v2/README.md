# Actual retained-T1 Reader/affine and ridge diagnostic

The independent bounded diagnostic completed on 2026-12-25 in HeptaRuntime job `1a2ac3a43be-d253-2480d`. All 256 retained T1 rows and all 34,816 causal weights matched the frozen Reader source arithmetic. It read 537 pinned originals and made zero new Reader, native, solver, V1-label or E calls. The original scientific results were unchanged.

The complete exact-rational output is retained at the path and SHA256 in `REMOTE_RETAINED_ORIGINALS.json`; its 3,668,894 original bytes are not included here. `DIAGNOSTIC_DISPLAY.stdout.json` is the exact stdout of a separate read-only display process. Its floating-point fields are displays of the original rational quantities, not outward-rounded bounds. The complete source, mathematical derivation, exact source bindings, original diagnostic exit/witness and original output locator are included.

## Observed T1 geometry

| Quantity | Approximate display |
| --- | ---: |
| Parent affine micro Brier | 0.24999716476872855 |
| Candidate affine micro Brier | 0.2493947769723002 |
| Affine micro gain | 0.0006023877964283511 |
| Parent affine probability range | 0.4999282944100366–0.5000744711260955 |
| Candidate affine probability range | 0.49652296174732075–0.5020477645118394 |
| Candidate affine micro accuracy | 0.7421875 |
| T1 rows potentially changing classification under the Reader error bound | 1 for each head |
| Nonbias second-moment trace | 0.00009940683100222695 |
| Centered covariance trace | 0.00001658615782385056 |
| Bias-eliminated Schur trace | 0.000016666958480609954 |
| Schur-based shrink-operator norm upper bound | 0.01678057204032811 |
| Original raw normal-equation residual, infinity norm | 4.80136093312625e-17 |

These T1 micro quantities have a different population and weighting from the subject/class-balanced V1 metrics. They are not replacements for the actual V1 rejection.

## What the proof connects

For the same fixed Q/K representation, the same positive causal weights, the original input geometry and the bounded parameter box, the frozen Rust arithmetic gives

\[
 |p_{\mathrm{Reader}}-p_{\mathrm{affine}}|\leq\frac{7}{4Q},\qquad Q=2^{24}.
\]

The proof includes dot nearest-even rounding, relation nearest-even rounding, the Rust integer division by two toward zero, and the final mean rounding. The two-head Brier-gain error is at most `7/Q`, approximately `4.172325134277344e-7`, for the same nonnegative normalized evaluation weights. It is not a balanced-accuracy bound without a margin condition.

The actual diagnostic establishes the needed retained-native/Reader-source Q/K and weight identities for T1. It does not establish equivalence of the HIA ELF and Reader on every possible input, and it did not execute actual T1 Reader predictions. The source-based probability and gain bounds remain explicitly conditional on the frozen formula and its domain. Applying the same theorem to every V1 row requires those same domain and weight conditions; this T1 check is not that separate empirical V1 check.

The original exact-feature Q24 objective gap is approximately `1.530208999193635e-17`. It transfers to the same finite T1 integer ridge grid with an upper bound of `delta + 7/(2Q)`, approximately `2.086162567291693e-7`. This is approximate optimality for that fixed training objective, not exact integer-grid optimality or a generalization result.

## Why the next method changes the ridge scale

For the original `lambda = 1/1024`, eliminating the penalized bias yields

\[
 S=A-\frac{\mu\mu^\top}{1+\lambda},\qquad 0\preceq S\preceq A.
\]

In the inactive-box exact normal equations, each Schur eigenmode retains a fraction `s/(s+lambda)` of the update obtained by dropping only nonbias ridge while keeping the original bias penalty. The actual trace of `S` bounds that fraction by about **1.68%**. This is an operator/eigenmode statement, not coordinatewise shrinkage relative to ordinary OLS. The retained binary64 solution has the nonzero residual shown above.

The measured probability range and the strong shrinkage identify a concrete underfitting mechanism. Further reducing the already tiny optimization gap cannot address the observed score amplitude. They do not establish that ridge is the only cause of V1 rejection, or that weakening it will generalize.

`source/METHOD_CONTRACT.json` proposes a single T1-derived scale, `eta = tr(S)/24`, with `lambda_w = eta/1024` and unchanged `lambda_bias = 1/1024`, input representation, box and utility gate. Actual T1 moments give `eta` approximately `6.94456603358748e-7` and `lambda_w` approximately `6.781802767175273e-10`. This is a different objective and needs its own diagonal-ridge optimality and rounding calculation. The proposal followed observation of V1; reusing V1 cannot be reported as independent generalization evidence. No new candidate was created by this diagnostic.

## Cost and original outcome

The internal observation measured 3.846718538 seconds of wall time and 3.758925346 seconds of process CPU before result serialization. It excludes interpreter startup, final output write/fsync and exit. The separate original HeptaRuntime terminal confirms exit zero and complete, durable output; no missing cost is relabelled zero. The 8 MiB result cap and CPU/address-space limits were retained.

The old `NUMERIC_REJECT`, selected parent, zero candidate next-use, incomplete historical study, and absent full RSI evidence all remain unchanged.
