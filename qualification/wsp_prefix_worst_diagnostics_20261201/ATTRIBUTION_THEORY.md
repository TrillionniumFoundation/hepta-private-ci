# Exact localization using stored values and occupancy, without a new policy DP

The input consists of two cases selected after the original results were revealed. This diagnostic is conditional on their authenticated stored graph, hidden matrix, heads, deployed actions, scores, values and occupancy. It supplies no new significance test, candidate, generalization claim or production permission.

## 1. A residual-corrected identity

Let K and E be the stored KEEP and EDIT action arrays. For any value vector v, define q_a(v) at a terminal action as its stored terminal payoff. At a continuation action it is the original ordered graph's real weighted sum of p times (v_after minus fee). All stored binary64 words are interpreted as exact dyadic rationals here; no transition row is normalized.

Use the saved floating value vectors v_K and v_E and the saved floating EDIT occupancy d. They are inputs, not solutions of a new recursion. Let P_E be the candidate transition matrix, with zero rows at terminal actions, and let e_initial be the unit vector at the initial node. Define

    x = v_E - v_K
    b_K = q_K(v_K) - v_K
    b_E = q_E(v_E) - v_E
    c = q_E(v_K) - q_K(v_K)
    f = d - e_initial - transpose(P_E) d.

Then c + b_K - b_E = (I-P_E) x by ordinary algebra. Multiplying by d gives

    x_initial = sum_i d_i c_i
              + sum_i d_i (b_K,i - b_E,i)
              - sum_i f_i x_i.

For the saved paired binary64 observation D, add the exact subtraction correction D-x_initial. Thus

    D = action term + Bellman correction + flow correction + subtraction correction.

The implementation verifies exact equality. It does three local action contractions per node and one sparse multiplication by the stored occupancy. Every edge product uses the original immutable d, v_K and v_E; there is no backward value update, forward occupancy update, optimal-action search or new policy DP. This remains a new exact arithmetic diagnostic, and its products and complete execution cost are reported.

The corrections matter. Treating stored floating values or occupancy as exact Bellman/flow solutions would silently drop them. Existing independent exact-DAG certificates are retained as prior evidence, including their exact initial delta; this diagnostic does not recreate their two exact policy DPs or their exact occupancy recursion.

The per-node primary term d_i c_i uses the saved candidate occupancy and a saved baseline-value reference. It is a residual-corrected algebraic attribution. It is not claimed to equal the exact-occupancy advantage term at every node. The full sum, including every correction and the final subtraction correction, equals the actually retained statistical observation exactly.

## 2. Weight-coordinate attribution at action flips

For each node whose saved actions differ and whose saved EDIT occupancy is positive, let a be the EDIT action and b the KEEP action. For continuation actions, let delta q_a be the exact difference of the corresponding saved head rows; for terminal actions set delta q_a to zero because B49 and all stored terminal scores are protected and checked.

Each hidden coordinate contributes

    t_j = (delta q_a,j - delta q_b,j) h_j,  j=0..48.

The actual stored score-margin change is

    [s_E(a)-s_E(b)] - [s_K(a)-s_K(b)].

Its difference from sum_j t_j is recorded explicitly as the floating readout residual. Every term uses exact dyadic arithmetic. Computing these 49 products is a new linear delta-score calculation; it does not invoke the original `strict_scores`, a full head forward, an encoder, or a parameter edit. Neural forward counts and these arithmetic counts are reported separately.

The output retains all 49 terms for every reached flip and a deterministic descending-absolute-value ranking, ties by coordinate index. A large term is an algebraic contribution to this pairwise margin, not a causal single-weight intervention, a universal feature meaning, a repair proposal, or permission to modify that weight.

## 3. Scope and checks

The case selector is immutable: the two per-domain worst saved EDIT-KEEP observations with original-order tie breaking. All source and input pins, protected B49 words, original selected compressed/raw frame identities, original graph/hidden/action/value/occupancy/score hashes and the already completed readback chain must be checked before attribution.

One manufactured control deliberately supplies inaccurate values and an inaccurate occupancy to exercise nonzero Bellman and flow corrections in a graph whose edge weights do not sum to one. A second checks a continuation-to-terminal score-margin attribution with nonzero rounding residual and zero protected terminal change. These are first controls of this new algebra, not repeats of old model tests.

The actual run has exactly two saved cases, no retry, no new policy/occupancy DP, no argmax rerun, no hidden/full-head/model forward, no candidate selection and no parameter application. The observed old negative result remains unchanged regardless of how informative the diagnosis is.
