# Analytic terminal permutation: causal, word-exact structural control

Status: **DESIGN_ONLY**. This document authorizes no new model execution, optimization, checkpoint change, production activation or holdout access. It defines a proposed new semantic profile for review.

## 1. Proposed program and the problem it addresses

Retain the original 85/48/4 renewal model, all 4,324 network words, transition tables, decoder confusion matrix, physical encoder and learned readout. Use its existing feature bank to certify only the direction of a terminal decision. When that direction proves the baseline terminal choice wrong, swap the **existing two terminal score words**. Do not change their magnitudes or add a common floating-point shift to Q.

This is a structural decoder edit. It is not a B49 or Q147 parameter edit, and zero parameter displacement must not be reported as proof that the policy is unchanged. The original endpoint task calls actions 4 and 5 SUBMIT_0 and SUBMIT_1. Here they are called the negative and positive terminal channels. This fixed-deadline benchmark is not itself a First-Passage/Reset or financial Call/Put payoff model.

The previously frozen planning.py already contains a structural P policy that replaces the terminal magnitude with analytic belief. That is prior work. The new proposal specifically preserves the old pair of score words and their competition with STOP/continuation, while requiring a certified direction under the normalized stored law.

Provisional profile name:

    hepta.joint-renewal.normalized-terminal-permutation-guard.v1

Its final API, source commitment and structural artifact schema belong to a separate runtime design. Neither the old 4324 guard nor the 4373 confidence-gauge profile changes meaning.

## 2. X83 is an existing causal model input

The deployed input layout is 43 public features, 33 mass coordinates and 9 bank entries. The bank consists of horizons min(t+1,6), min(t+2,6),6, each with thresholds -0.5,0,+0.5. Therefore zero-based feature 83 is bank[7]: the deadline-six event coordinate > 0.

In both the pinned NumPy deployment and the current native encoder, this value uses:

| Input | Existing source | Information boundary |
|---|---|---|
| Initial mass | Public prior_distance and the admitted grid | Already shared by the original model |
| Transition matrices | Complete stored checkpoint tables selected by public duration/drive | No hidden generating-law parameter is fetched |
| Observation likelihood | Stored confusion matrix and public reliability | Same fitted decoder law as the original model |
| Successful history | Observations whose completion boundary has occurred | No future packet or uncompleted observation is read |
| Future schedule | Public drives and durations through boundary six | Causal only within this benchmark's explicit public-schedule contract |
| Threshold event | Stored coordinates strictly greater than zero | Same endpoint event already encoded in bank[7] |

The new selector must consume the bank[7] returned by the actual native encode_prediction call. It must not invoke Oracle, teacher_posterior, Bellman Q, read graph.posterior, accept a caller-supplied posterior, or read private packet contents/future labels. The reference Oracle is useful for offline validation; it is not a policy input.

The original NumPy represent and OwnTableLaw/Oracle use the same prior, stored T/C and observed history in exact arithmetic. They need not produce identical F64 words. Native probability uses a filtered sum, while teacher_posterior collects the event and uses contiguous_probability_sum. This reduction distinction is retained.

The earlier B49 development source authenticated X83 through an absolute 2^-41 raw-program envelope and checked it against the archived reference. Its SIGN_SOURCE artifact is disclosed development evidence, not authorization to copy its oracle labels into this controller.

Public future drives are an assumption of the supplied task. They are not presumed observable in a real financial market. The proposal does not resolve checkpoint-law calibration error, unknown physical dynamics or market uncertainty.

## 3. The normalized interval is essential

The raw table rows are close to one but are not exact probability rows. A raw endpoint is a positive-operator calculation, normalized at successful observations; it must not be silently renamed the exact normalized-law posterior.

Reuse the source-bound native numerical admission and NormalizedLaw implementation. The admission checks dimensions, finite nonnegative tables, row sums inside 1 +/- 2^-30, confusion entries in [1/128,1], nearest-even arithmetic, gradual underflow and the supported causal six-boundary/at-most-three-observation domain.

For raw bank value x and epsilon=2^-41, NormalizedLaw first constructs an outward nonnegative raw band. It then applies multiplicative table/decoder row-sum factors and intersects with [0,1]. If a,b enclose transition row sums and cmin,cmax enclose confusion row sums, the endpoint factors use:

    lower = a^ell * cmin^m / (b^6 * cmax^m)
    upper = b^ell * cmax^m / (a^6 * cmin^m)

Here ell is the last successful observation tick and m is the number of successful observations; both come from the actual validated State. All operations use the existing directed Band arithmetic. The implemented factor enclosure, not these rounded textual formulas, is authoritative.

Consequently [L,U] for the normalized posterior is **not** simply x +/- 2^-41. No old NumPy raw-program certificate is silently promoted to a normalized or native guarantee.

The selector's direction is:

- If L > 1/2, the positive terminal channel 5 is certified strictly better.
- If U < 1/2, the negative terminal channel 4 is certified strictly better.
- Otherwise KEEP the complete baseline score array.

Comparisons are strict. Model/public/FP admission failure refuses the semantic profile. A well-formed interval crossing one half is a legitimate KEEP case. Unexpected interval or state errors remain explicit failures of qualification; they cannot be converted into a successful certificate.

## 4. Frozen decoder contract

Let q[0..6) be the finite F64 baseline scores produced by the unchanged native predictor, and mask the admitted legal mask. The current task guarantees mask[0]=mask[4]=mask[5]=true. Actions use an ascending-index scan and strict greater-than replacement.

Conceptual algorithm, with actual arithmetic/source pins to be frozen before implementation qualification:

    a0 = first_legal_argmax(q, mask)
    after = bitwise_copy(q)
    if a0 not in {4,5}: return after
    if q[4] == q[5]: return after     # numeric equality includes +0 == -0
    [L,U] = native_normalized_endpoint(bank[7], public, state)
    desired = 5 if L > 0.5 else 4 if U < 0.5 else NONE
    if desired exists and desired != a0:
        exchange after[4].to_bits() and after[5].to_bits()
    return after

No threshold, factor, coefficient or candidate is chosen by final outcomes. The guard does not emit new terminal magnitudes, average scores, add common shifts, divide by confidence, or replace NaNs with numeric values. Invalid network scores are excluded by admission.

The actual implementation may exchange f64 variables directly if the operation is demonstrably a bit-preserving move. Qualification records both original terminal words and their final positions. Numerical equalities and word equalities are reported separately.

## 5. Strict F64 and first-index proof

Let M=max(q4,q5). Swapping the two terminal words preserves their exact two-element multiset and hence the same maximum value. Scores 0,1,2,3 retain their original F64 words, and legalities are unchanged.

If the baseline winner is in 0..3, every terminal value is no greater than that winning score. Any equality with a terminal still loses to the earlier action index. Neither a different early action nor a terminal can become the winner. In the proposed lazy implementation this case returns before any interval computation.

If the baseline winner is terminal and q4 != q5 numerically, one terminal word is strictly larger. It must also be strictly larger than all legal earlier-index scores: otherwise an earlier action would win the baseline. Moving this larger word to the certified desired channel therefore changes the action to exactly that channel, with no new tie against STOP or continuation.

If q4==q5, swapping cannot change their numerical order. The design explicitly returns KEEP, including signed-zero-only differences. If any terminal ties an earlier legal action, that earlier action wins before and after. These cases do not require an approximate margin or a ULP nudge.

The proof does not depend on approximate equality, tanh/sigmoid oddness or a particular summation reduction. It uses the already produced finite score words and the action-order contract. It therefore avoids the extra roundoff introduced by adding a confidence difference to all continuation scores.

The proof is conditional on both terminal actions having the same admitted legal status, here true. It is not automatically valid for a new task where one terminal is disabled or where the tie order is different.

## 6. All-state gross value theorem and its limits

Let p*(s) be the exact normalized stored-law endpoint probability. The two terminal payoffs are

    R4(s) = 1 - 2 p*(s),   R5(s) = 2 p*(s) - 1,   R0(s)=0.

If baseline channel 4 is swapped to 5 because L>1/2, the immediate gain is 4(p*(s)-1/2), with a strictly positive lower bound 4(L-1/2). The other direction has gain 4(1/2-p*(s)), bounded below by 4(1/2-U). At all KEEP terminal states the difference is exactly zero.

Every STOP/continuation action is unchanged. Transition probabilities, timing, charges, READ/REPAIR behavior and physical state transitions therefore remain identical up to the terminal submission label. In the finite causal DAG:

    Delta(s) = terminal_gain(s)                 at baseline terminal decisions
    Delta(s) = sum_{s'} P*(s'|s,a0) Delta(s')    at continuation decisions.

All branch probabilities are nonnegative. Backward induction proves Delta(s)>=0 at every admitted state. A root gains strictly only if its baseline trajectory has positive probability of reaching a strictly improved terminal decision. No positive root gain is asserted before the actual frozen cohort is evaluated.

This proves a sufficient monotone terminal repair. It does not optimize whether to WAIT, READ, REPAIR or STOP. Continuation-Q defects and globally compensated negative-local-advantage strategies remain outside the proof.

The statement uses the **normalized stored law**. The raw weighted-DAG law is different. Reporting a raw-law result would require its own sign premise or independent full-policy gate. A normalized sign enclosure is not assumed to certify the raw law near one half.

There is no new terminal transaction cost in this benchmark. A future no-trade band, asymmetric financial payoff or transaction/slippage cost changes both the terminal optimum and the relevant interval decision. Such a task requires a new contract. This proposal alone does not establish First-Passage/Reset, Call/Put economics, trading profit or correctness under an unknown market law.

## 6A. Restricted global gross optimum and an uncertainty gap bound

Define the comparison family explicitly: all policies obtained solely by state-dependent permutation of the existing terminal score pair, with the same baseline score words 0..3, legal mask, tie order, physical/weight words and transition law. Every member has the same STOP/continuation choices and termination timing. This family does not include arbitrary Q/B/body edits or altered payoffs.

At a baseline terminal decision with numerically distinct terminal scores, either terminal class is attainable by a permutation. Selecting the correct normalized-law direction maximizes the terminal payoff. At an equal-score terminal pair, permutation changes no numerical decision; there is only the original attainable action. STOP and continuation states likewise have no action choice in this restricted family.

If the normalized band decisively determines the direction at every swappable terminal state of the full graph, the proposed rule attains the maximum gross value of this restricted family **simultaneously at every state**. If the premise is checked only on states reachable from a particular root, the conclusion is only for that root and its reachable subgraph. The proof is independent terminal maximization followed by the same nonnegative continuation recursion. It is not a full weight-space, full-policy or NDU optimum. An unswappable tie is already optimal among permutations but need not realize the unconstrained Bayes action.

When a valid band crosses one half, KEEP can be suboptimal within the restricted family. For a swappable terminal state, the exact gap to the restricted oracle is bounded by:

    old action 4: max(0, 4*(U - 1/2))
    old action 5: max(0, 4*(1/2 - L)).

At a certified correct or corrected terminal, the gap is zero. At an unswappable equal-score pair or STOP, the restricted gap is also zero. A rigorous executable upper bound must evaluate these expressions outward, not assume ordinary RN arithmetic already encloses them.

Let D(s) denote the resulting terminal gap upper bound. At continuation states propagate

    D(s) = sum_{s'} P*(s'|s,a0) D(s').

Then 0 <= V_family_opt(s)-V_permutation(s) <= D(s). This is the same fixed continuation occupancy as baseline, so a root bound is equivalently its terminal-occupancy-weighted uncertainty gap. Native branch interval upper bounds and outward sums can provide a conservative executable enclosure without substituting a point estimate for the normalized law.

No gap values are calculated by this design document. Bounds spanning one half, or a positive D(s), do not justify a new sample, a threshold change, a label injection or an outcome-conditioned second candidate.

## 7. Information and parameter budgets

The mathematical direction calculation uses inputs already computed by the baseline physical encoder and the checkpoint's existing parameter tables. It adds no observation or oracle label to the policy. Evaluation may compare to archived/reference outcomes but cannot feed them back into the selector.

Nevertheless the program gains access to an analytic input after the learned hidden/readout path. That is an explicit change in decoder structure and representational access. A real affine B49 impossibility on H49 does not rule out this richer decoder.

All original network/tables/decoder words remain immutable. Parameter L2 displacement is zero and the count of changed neural parameter words is zero. Those facts are reported together with the fact that control semantics change.

A generic tensor patch roundtrip requires a nonempty genuine patch and must not be satisfied with a fabricated same-bit edit. A structural-program manifest has its own semantic version, source identity, artifact owner and inverse to the original control profile. It may share a pinned weight artifact but must not borrow the 4324 or 4373 typed weight capability.

The runtime design should admit a closed, compiled operator choice, not caller-provided code, scores, graph, masks, posterior bounds or a PASS flag. The candidate's identity binds the baseline checkpoint bytes, public semantics, native source/build, normalization admission, tie order and exact permutation rule.

## 8. NDU cost comparison

Compared with the current full 4373 confidence-gauge program, this design requires no appended 49-coefficient dot product or second sigmoid, and no common Q-score additions. It must reuse the same baseline encode_prediction result, including bank[7], rather than executing a second body.

Extra work still exists: a control predicate, possibly the normalized interval calculation, possibly a two-word exchange, and setup/admission/cache work. Zero added neural heads does not mean zero runtime cost or a measured speedup.

The expensive interval gate is evaluated only when the baseline winner is terminal 4/5 with distinct terminal scores. Such a decision ends the trajectory. Therefore it is invoked at most once along any admitted trajectory. The cheap predicate can be evaluated at each decision, between one and seven times under the normalized law. Candidate and baseline continuation occupancy are exactly the same.

One useful accounting decomposition is:

    extra_cost = C_setup/amortization
                 + k_check * E[N_decisions]
                 + k_band * P(interval_gate_invoked)
                 + k_swap * P(swap)

with E[N_decisions] in [1,7] and P(interval_gate_invoked)<=1. The constants must be measured/converted in the declared NDU cost unit; current work does not assign them numeric values. A model-bound cache of the same factor computations is a possible later implementation optimization, not a result already demonstrated.

Full-state gross noninferiority does not imply full-state net noninferiority. Any zero-gross-gain state can lose net value when extra cost there is positive. An aggregate objective may instead compare the predeclared distribution's gross lower bound with its measured extra expected cost and edit/setup amortization. It must not choose only positive-gain worlds after observing outcomes.

Qualification/full-graph verification costs are distinct from per-trajectory inference overhead and from production latency. A lower count of extra heads is an operation-count comparison only.

## 9. Before any scientific execution

The next implementation protocol must freeze:

1. The separate semantic profile and structural artifact/rollback contract, with zero genuine weight edits.
2. The exact shared baseline encoder path, candidate permutation, lazy normalized gate and first-index decoder, including build flags and floating environment.
3. Synthetic boundary cases: STOP/continuation ties with terminals, equal terminal scores, signed zeros, strict and unresolved posterior bands, both permitted terminal directions, illegal schema/metadata and source tampering. No numerical tie nudge.
4. Actual inputs and cohort membership before outcome access. Reuse only the existing original 128 for development qualification until the parent separately authorizes a new independent cohort.
5. Actual exported bank[7], normalized [L,U], baseline/after terminal words, all unchanged score words, masks, actions and gate/swap indicators. Existing 08 traces do not include the needed bank[7] in their research row schema, so no new inference result can be claimed from those traces alone.
6. Full current-native normalized policy validation and an independent value/byte audit. Historical NumPy or 08 strict word parity must be reported separately if a new build differs; expected words are not silently replaced.
7. NDU setup, per-decision, per-terminal and artifact/verification costs, including the boundary between merely declared cost and independently calibrated cost.

Existing P magnitude replacement and the frozen B49/4373 gauge arm provide relevant ablation questions, but a concrete same-backend ablation list, endpoint identities, budgets and acceptance rule must be frozen before running it. No fresh512/final1024 access or production deployment follows from this design document.

## 10. Source basis

The separate SOURCE_MAP.json lists the exact already read files and SHA256 identities. Key anchors are:

- joint_deploy.py: represent, bank ordering, and the original 85/48/4 predictor.
- joint_task.py: public future schedule, current-at-due history, legal mask, deadline-six terminal reward and Oracle separation.
- planning.py: OwnTableLaw and existing structural P analytic-belief replacement.
- value_graph.py and the original B49 study: X83 reconstruction, archived-law direction admission and existing finite-state evidence.
- Native lib.rs: mass, probability, encode_prediction and the current finite legal mask.
- Native b49.rs plus B49_GUARD.md: the raw positive-operator numerical admission and 2^-41 theorem.
- Native policy_normalized.rs: row-sum factors, actual State history checks and normalized endpoint enclosure.

No theorem in this document relies on exact old/native hidden-word equality or on transferring the old affine certificate to different native features.
