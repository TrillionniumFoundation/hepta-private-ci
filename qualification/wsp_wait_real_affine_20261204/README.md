# Fixed native tables: exact obstruction for a real affine WAIT head

## Result and scope

Both previously exposed fixed-B cases admit an exact positive Farkas certificate using their original 50-row supports. The 49 nullspace coordinates are rationally zero. This is a new algebraic diagnosis of those old data, not another policy evaluation or a new held-out result.

| Fixed terminal table | Terminal-target rows | WAIT-target rows | Positive multipliers | Exact-null coordinates | kappa, decimal display |
|---|---:|---:|---:|---:|---:|
| Actual trained B | 28 | 22 | 50 | 49 | 0.1992949390740072 |
| Previously compiled B | 27 | 23 | 50 | 49 | 0.18310833148931432 |

The precise model class is an **idealized real-arithmetic continuation head over frozen native hidden and terminal tables**. The 48 native hidden words plus bias 1, and the native STOP/PUT/CALL scores produced by each fixed B, are treated as exact rational constants. Only the WAIT head's 49 coefficients range freely over the real numbers. No L1 or Linfinity budget is imposed in this new theorem. This does not reinterpret the encoder or B as a fully real-arithmetic network.

For each retained state, let T be the largest fixed terminal score. The old restricted oracle had a unique target separated from every competitor by more than epsilon = 2^-20. A terminal target requires h.w <= T; a WAIT target requires h.w >= T. These weak comparisons are necessary irrespective of a stricter tie rule. The other continuation heads cannot repair a violation of the comparison between WAIT and the terminal winner.

Writing the signed rows as A.w <= b, the stored certificate gives y >= 0, sum(y)=1, A^T y = 0 and kappa = -y^T b > 0 exactly. Therefore, for every real coefficient vector, at least one necessary score comparison is violated by at least kappa. The bias coordinate additionally proves that terminal and WAIT groups each carry mass 1/2. Their weighted hidden centroids coincide while their signed threshold requirements conflict.

A score-comparison violation is not an oracle-value regret of size kappa. The strict oracle gap separately establishes that selecting a different action violates the retained local epsilon objective.

## What this resolves, and what it does not

Increasing the coefficient budget alone cannot make a real affine WAIT head reproduce all these selected local targets while both native hidden and terminal tables stay fixed. This separates an obstruction in the chosen function class from mere exhaustion of the original small norm budget.

It does not prove that root return cannot improve, that a better policy must fit every local oracle label, that one named input feature is missing, that changing the encoder/B/nonlinear head cannot help, or that arbitrary native-F64 coefficients are impossible. Native floating-point rounding and overflow are outside the unbounded real-coefficient theorem. The old native-F64 proof still has its original L1 <= 128, Linfinity <= 16 budget and remains a separate valid certificate.

In particular, the original native features already include accumulated charges. Neither this proof nor the separate all-real-cost frozen-policy diagnosis identifies an absent charges feature. Any later comparison of linear reward-minus-cost with clipped NDU must distinguish the fixed native state from an additional counterfactual initial cost and must state whether its domain is the closure from every state at zero extra cost or the actual root-reachable closure.

## Exact lineage and no repeated training

The sole input archive is the prior q147_evidence.tar.gz: 672,711 bytes, SHA-256 c05c7610f2a31e0a095d86c66ec5b69250aa78bb3aec58524dff4a0fff47cf32. It already binds the old native hidden exports, two B cases, fixed64 schedules, reference-oracle intervals, original bounded certificates and source protocols. Those prior native/oracle constructions are not reimplemented here.

The actual trained checkpoint remains 608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937. The compiled-B checkpoint is 3d417f6c949be04fe13ad8ad8e3961508b2e088f47f6591826a86452fb408a8c. The old fixed reference packet remains 776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7. Full source pins and all support row identities are included in the seal/proof. No new policy parameter vector is generated.

As an additional lineage check, each old displacement row is rederived as
old_rhs = signed_T - signed_h.w_anchor + original_native_error_bound.
The new full-weight real row uses signed_T alone. The original gamma_98 error bound is checked only at its original budget; it is not extrapolated to arbitrary coefficients.

## Sequence and execution

The original numerical certificates and their almost-zero residuals were known before planning. The plan explicitly records this post-outcome motivation. PLAN.md, THEOREM.md and all three programs were sealed before any new real-data exact solve. Four deterministic algebra fixtures had already passed.

SEAL.json was written at 2026-12-04T23:33:05.241344+00:00 with SHA-256 5e8d7fe218193ebdd5ca35da5c2f88dc4e33800d04b50fb9f589c23503259891. The sole real-data execution began at 23:33:05.532569+00:00. Each original support used one fixed chart with its last multiplier set to 1 and one 49x49 fraction-free Bareiss solve. No support, chart or tolerance was changed. Both charts were nonsingular; all normalized multipliers were strictly positive.

The two solves plus source/member/row checks took 1.4503 seconds wall and 1.4411 seconds CPU inside the solver process. The supervising process measured 1.5194 seconds wall. It enforced a 150-second wall timeout; the child enforced 120 CPU seconds and 1 GiB address space. There were zero native/model calls, new worlds, optimizer calls, gradient steps or live changes.

The independent checker imports neither the solver nor its constructor. It derives signed hidden/terminal comparisons again from the old archive, verifies both exact certificates and rejects four corruptions per case: negative multiplier, nonzero exact residual, forged kappa and rebound support. Its run took 0.7212 seconds wall and 0.7207 seconds CPU. This is independent algebra checking, not a new implementation of the historical CTMC oracle.

A peer mathematical review after execution confirmed that the mixed frozen-native-table/real-continuation class is well defined, the comparison signs and Farkas implication are correct, and kappa must be described as a score gap rather than an oracle-value gap. Exact source/checker review remains distinct from that conceptual review.

## Recheck without solving

Place the original archive at a known path and run:

    python3 -B verify_certificate.py --archive /path/to/q147_evidence.tar.gz --self-test

The checker uses only the Python standard library. It performs no model inference, optimizer call or exact linear solve. PROOF.json contains every exact multiplier and contradiction fraction; INDEPENDENT_CHECK.json contains the retained verification result. RESULT.json and EXECUTION.json retain timing and all input/source bindings. CHECK_EXECUTION.json binds the check invocation and output.

The input archive is intentionally referenced by its existing immutable hash instead of being silently republished as new data. Its selected hidden/native/oracle evidence is required for verification; a hash alone does not reconstruct those bytes.
