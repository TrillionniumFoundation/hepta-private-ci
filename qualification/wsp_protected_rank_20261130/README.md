# Protected readout edits: mechanism reproduction and a precise obstruction

This stage implements a small, independently checked version of the constrained Fisher direction in equation 3 of [FWSP, arXiv:2611.34612v1](https://arxiv.org/html/2611.34612v1), submitted 25 November 2026. It also supplies an exact rank witness for a narrower Hepta question. It does not reproduce that paper's language-model benchmark numbers, use its unretrieved code, or claim any actual Hepta improvement.

## What has already been learned

The five research parents use a fixed 85 -> 48 -> 4 network. Appending the bias gives H with 49 columns; the continuation parameters have 147 entries and Belief has 49. Source is pinned to hepta-private-ci commit def96748960a30eaf917bd43a368cfddddfd547f, under tools/hcsn/wsp_20261122_next. The actual trading adapter is a different artifact.

The joint_task.py objective is sign(X at deadline 6), even when submitting earlier. The deployment mass follows stored CTMC transition tables and the nine bank entries are endpoint exceedance probabilities. These entries are consistent with this declared target. They are not first-passage probabilities. SUBMIT_0/1 has not been identified with financial Call/Put.

The earlier absolute-score ridge experiment is already recorded in PR6984 at 1c5125c5462a45a1b91170ebad82f348e282df92. It improved its surrogate while all five edited parents failed the fresh per-world loss gate. This stage does not repeat it. The question is which preservation promises an analytic edit can actually satisfy.

## Three different preservation promises

1. Centroid preservation: K.T @ delta = 0 for a small set of selected mean feature vectors.
2. Exact affine preservation: H_keep @ delta = 0 at every specified protected state, interpreted over real numbers whose values are the stored binary64 dyadic rationals.
3. Execution preservation: the actual rounded scores or selected actions remain unchanged under the recorded operation order.

These promises are not interchangeable. The supplied two-state control has mean [1,0] and edit direction [0,1]. Its mean logit is unchanged, but individual logits move by +1 and -1 and one argmax changes. A centroid constraint therefore supplies no general statewise tail or policy guarantee.

## Reimplemented constrained Fisher kernel

For symmetric positive definite A, contrast v and linearly independent columns K, minimize

    0.5 * delta.T @ A @ delta - v.T @ delta
    subject to K.T @ delta = 0.

The stationary equations are A delta - v + K nu = 0 and K.T delta = 0. Solving them gives

    delta = solve(A,v) - solve(A,K)
            @ solve(K.T @ solve(A,K), K.T @ solve(A,v)).

The implementation uses solves, not an explicit matrix inverse. Controls compare it with an independently parameterized nullspace problem and check the KKT residuals. Computation is float64; those residual checks are not exact arithmetic certificates. No gain normalization, parameter mutation, or quality acceptance is attached to this helper.

If every protected vector spans R^49, the exact feasible subspace is {0}. The optimal constrained direction then contains no useful nonzero affine edit, irrespective of the covariance, contrast or editor intelligence. Conversely, incomplete span does not prove that any useful policy edit exists.

## Exact full-rank witness from binary64 words

Every finite binary64 value lies in Z[1/2]. Let p = 2^31 - 1. Reduction modulo this odd prime is a ring homomorphism because 2 is invertible. The bit decoder extracts the signed integer mantissa m and exponent e directly, and computes m * 2^e modulo p. Since 2^31 = 1 modulo p, negative as well as positive exponents reduce modulo 31. Subnormals and both signed zeros are handled without a floating-point arithmetic conversion.

A nonzero 49 by 49 determinant modulo p implies the corresponding determinant is nonzero as a rational number and as a real number. Therefore those 49 original rows certify full column rank of H_keep. An independent square elimination checks the selected witness; it is separate from the streaming basis construction. Control cases compare the bit decoder with Python's independent integer-ratio conversion.

For any continuation matrix edit D with three columns, H_keep D = 0 then forces D = 0. This is a proof about preserving every protected exact affine logit, not an estimate from a singular-value threshold. A rank smaller than 49 modulo p is only a lower bound on real rank: it produces INCONCLUSIVE, never a rank-deficiency or impossibility claim.

## Floating-point limitation that must remain explicit

Take H = [[1/4,1],[1/8,1]], which has full real rank, and a nonzero first-coordinate update equal to the smallest positive binary64 subnormal. Multiplication by either 1/4 or 1/8 rounds to zero under round-to-nearest with gradual underflow. Starting from zero weights, both actual rounded logits can remain bit-identical.

Consequently the rank witness does NOT prove uniqueness of a rounded-output-preserving weight edit. It cannot replace the native numerical profile, actual score comparison, tie-breaking, exact policy-cell checker or model quality gate. This distinction is a tested counterexample, not a tolerance adjustment.

## Planned real-data diagnostic, not yet executed

Read the five already authenticated hidden archives and ORIGINAL_PROTOCOL.json. In each parent's original GEN graph-list order, visit the graph's row_start:row_end slice in ascending row order. Stop at the first 49-row full-rank witness or after 2,048 visited rows. Do not scan an unrelated archive prefix, resample, choose another prime, or extend the cap after seeing a result.

The private witness retains the exact original selected row bytes and their protocol coordinates. A public summary may contain only parent identity, input hashes, counts, determinant and theorem scope. No new encoder or head forward, graph, Bellman DP, candidate, neural gradient or entropy draw is permitted. An execution adapter and source/protocol seal remain a separate stage.

This diagnostic can reject an overstrong exact-logit preservation specification before expensive editing. It does not reject action-margin preservation, prove the representation sufficient, or close the new-world and trading-quality blockers. Existing fixed-B policy-cell edits remain separate, potentially nonzero alternatives.
