# Independent review of saved C_REGRET decomposition

Date: 2026-12-21. Reviewer: /root/joint_review. This is a static mathematical/source review. The reviewer started no numerical calculation, policy evaluation, fitting, or experiment, and changed no original result.

## Verdict

No blocking mathematical defect was found in the proposed fixed-archive self-consistency audit. The total-regret identity, each policy's own occupancy, terminal/continuation partition, and E6-minus-candidate sign are correct for the fixed finite normalized learned legacy law.

The new script verifies exact identities among saved assets. It does not independently recompute occupancy flow, rerun the Bellman witness, or reprove C optimality. Execution and its recorded pass counts belong to the separately authorized audit, not this static review. The reviewed scope addendum correctly states these limits.

## Sources inspected

All files below are on main under /private/tmp/hepta-main-research-delta-d01ae8c518bc/.

- ownc196_regret_audit_d01ae8c518bc_v1.py: 20,436 bytes; SHA256 ee00d52b0f1b303a727892a322280e8223e4b796fc4017b95189228ab41013a2.
- ownc196_regret_protocol_d01ae8c518bc_v1.json: SHA256 651cd91b5f24de7aa439be9b33d9d48c279e6b9b9e0c5832bd46a729646984b5.
- ownc196-regret-scope-addendum-v1.json: SHA256 023dfc99d3fa32bafee94a40a5453a0cc9bbefce7a6cfb9cc99ca240443ca004.
- ownc196-regret-source-references-v1.json: 59,663 bytes; SHA256 65a501f21cfcba8275aa1ad7337dac28955659c9045a545b34fc8e1bc77991af. It preserves sources at the supplied fixed Git ref 95db28a.
- ownc196_original_value_core_95db28a.py: 14,774 bytes; SHA256 2f0127f8c9207a15047ec1a46fb6ecefcede8eab64f24c9f616bb2d701c0e82f; Git blob fd4927702f51bd967e63cc4268b864bb7b062d1c.

Relevant preserved source blobs:
- evaluate_heads.py: 425eb0b64b116cb1c90111ce7a6955548bb06174.
- exact_graph.py: 69981158de31e8d3c47b20dc8afacddb80df94c1.
- prior_evaluate.py: 89804e100b12eb31484dd4f9ff48cda3f4575e07.

The script pins archive SHA256 0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641 and index SHA256 05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553. This reviewer read those declared identities but did not independently open the complete archive.

## 1. Definitions agree with the original source

The states form a finite DAG rooted at 0. value_core.parse_law requires continuation successors j > i with tick(j) = tick(i) + 1, a positive continuation row mass, and exact normalization with Fraction arithmetic. Masses and fees are nonnegative. Exact arithmetic is relative to the normalized stored numeric words, not unknown real-world probabilities.

Terminal actions are T = {0, 4, 5}; continuation actions are {1, 2, 3}. A complete fixed policy pi selects a legal action at every saved state. Terminal choices earn the stored legacy reward r(i, pi(i)) and have no successor decision. Continuation choices pay each outgoing edge's fee f(i,j).

Let g_pi(i) be the expected immediate reward: terminal reward at a terminal choice, otherwise minus the expected edge fee. Let P_pi(i,j) be the continuation kernel, with a zero row for terminal choices. Then:

V_pi(i) = g_pi(i) + sum_j P_pi(i,j) V_pi(j).

For the saved C potential:

Q_C(i,a) = r(i,a), for a terminal action;
Q_C(i,a) = sum_j p(i,j|a) [C(j) - f(i,j|a)], for continuation;
gap_C(i,a) = C(i) - Q_C(i,a).

exact_graph.max_dp and prior_evaluate.verify_max_witness use these exact equations. The original evaluate_heads execution calls the full witness for the learned law. A valid maximum witness makes every legal action gap nonnegative.

Occupancy d_pi(i) is expected visits to decision state i from root 0. In this DAG it is also reach probability. It includes the final terminal decision. Its sum over states is expected inclusive decisions, not a probability normalized to one.

## 2. Proof of the total identity

Occupancy obeys:

d_pi(j) = 1[j = 0] + sum_i d_pi(i) P_pi(i,j).

Set e(i) = C(i) - V_pi(i) and delta(i) = gap_C(i, pi(i)). Subtract the policy-value equation from the Q definition:

e(i) = delta(i) + sum_j P_pi(i,j) e(j).

The finite strictly forward DAG permits substitution until every path terminates. There is no infinite-horizon remainder or convergence assumption. Alternatively, flow conservation cancels every non-root potential:

sum_i d_pi(i) [C(i) - sum_j P_pi(i,j) C(j)] = C(0).

The expected total immediate reward is sum_i d_pi(i) g_pi(i) = V_pi(0). Subtraction proves:

sum_i d_pi(i) gap_C(i, pi(i)) = C(0) - V_pi(0).

Optimality makes the terms nonnegative and justifies the word regret. The equality alone does not prove optimality: a consistent arbitrary potential and its Q can also telescope. Rechecking the saved root equality is not a replacement for the original all-action Bellman maximum witness.

The audit implements the intended saved-asset identity. It checks state/action axes, equality of saved regret occupancy with the saved PMF occupancy, selected gap = saved C - saved Q, contribution = occupancy * gap, original channel summaries, and the saved legacy root value.

## 3. Boundary conditions

### Edge fees

Continuation Q already includes each edge fee inside sum p(C_child - fee). Policy value uses the same convention. No extra fee term should be subtracted from occupancy-weighted regret. Subtracting cumulative path fees again would double count them. Earlier edge fees are accounted for by earlier continuation decisions; a terminal decision pays its own reward once.

Matching finite cost semantics are essential. Nonnegative costs are enforced by this source, although the finite telescoping algebra would also work with finite signed costs. Only costs present in the saved law are represented. No inference/training compute price is established.

### Terminal choices and leaves

A terminal choice still contributes d_pi(i) gap_C(i, pi(i)). Its gap need not be zero: stopping can be worse than the best continuation. Dropping all terminal-state contributions invalidates the identity.

The induced terminal row of P is zero. The state's own occupancy is still counted. Any conceptual absorbing state after it lies outside the saved decision-state sum and has no future reward. A different representation with no legal action at an absorbing state would require a different schema.

At a valid DAG leaf, a legal continuation cannot have its required strictly later child. Because the source requires a nonempty action mask, valid leaves terminate. The original PMF checks unit terminal mass and calls = continuation + 1. If the root terminates immediately, the entire identity is its one terminal gap.

### Zero occupancy and unreachable actions

Unreachable states have occupancy zero and contribute zero. The audit keeps their rows and never divides by occupancy. Their selected actions must still be legal and their selected Q/gap defined, even at occupancy zero. This is appropriate for the complete-policy contract and does not qualify illegal unreachable actions.

A legal unselected action has no separate occupancy term. Its Q/gap is part of the original optimality witness. The new audit does not independently recheck all such unselected Bellman equations. Tied optimal selected actions contribute zero regardless of occupancy.

## 4. Canonical PMF occupancy versus legacy value

exact_graph.complete_pmf propagates masses through the fixed selected actions and normalized continuation edges. Posterior-dependent binary payment is assigned only after reaching a terminal choice. exact_graph.posterior_canonical changes terminal rewards but leaves the transition structure, masks, and fixed policy unchanged.

Therefore canonical PMF occupancy equals the occupancy needed for the same fixed policy's legacy regret. The terminal payment cannot change a preselected path law. The root value must nevertheless be the saved legacy value, as used by the audit. Canonical PMF mean or CVaR cannot replace it.

This reuse would be invalid if changed rewards caused a policy to be recomputed, if outcomes changed later transitions, or if normalization differed. None of those operations occurs in the proposed frozen-policy audit.

## 5. E6 channel differences

For each policy pi:

R_pi_terminal = sum over pi(i) in T of d_pi(i) gap_C(i, pi(i));
R_pi_continuation = sum over pi(i) outside T of d_pi(i) gap_C(i, pi(i));
R_pi = R_pi_terminal + R_pi_continuation = C(0) - V_pi(0).

E6 and candidate each use their own action word and occupancy. Their C potential and law are shared; their occupancy vector need not be. The script does this correctly.

For channel differences defined as E6 regret minus candidate regret:

Delta_terminal + Delta_continuation
= R_E6 - R_candidate
= [C(0) - V_E6(0)] - [C(0) - V_candidate(0)]
= V_candidate(0) - V_E6(0).

Positive total means higher candidate legacy expected return. Either individual difference may be negative. Equal-world group means preserve this identity by linearity when membership and weighting remain fixed. This averaging gives no independence assumption or generalization guarantee.

The partition is descriptive algebraic attribution. Each policy changes which states it reaches, their occupancy, and which channel contains each selected decision. Continuation gaps also contain the optimal future C potential. Thus a channel difference is not the return from intervening on only terminal decisions or only continuation decisions while holding the other channel fixed. It is not a CVaR, independent-law, NDU, new-world, or foundation-model capability proof.

## 6. Qualification and handoff

The script's intended work is exact saved-asset verification and grouping over 305 previously exposed worlds and seven candidates. It does not import model modules, choose new policies, fit, rerun DP, or generate new worlds. The reviewer observed no execution and claims no independently reproduced numerical pass count.

The proposed audit additionally compares relative totals with original per-world gains and group aggregates, including negative-root counts. If the complete declared E6 baseline set is unavailable, it explicitly suppresses E6 comparisons instead of silently changing the population.

On successful execution, hashes and Fraction equations support reproducible self-consistency of the selected archive. They do not replace original flow, optimality, or provenance witnesses. The scope addendum explicitly separates those responsibilities.

The verdict was sent directly to /root/source_checkpoint before its separately controlled audit: no blocking mathematical issue for this fixed-archive audit, subject to the stated limits. That agent later reported its own successful run; this review does not present that report as a reviewer rerun.
