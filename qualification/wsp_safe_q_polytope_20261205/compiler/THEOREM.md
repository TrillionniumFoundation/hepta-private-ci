# Safe-action polytope for a fixed TRAIN64 reference

## Status and scope

This is a prospective construction for one new Q-only proposal, written after the existing TRAIN64 optimal-map infeasibility results and the three charge ablations became known. It does not turn TRAIN64 into a holdout. No new forward call, optimizer call, candidate, entropy draw, or fresh64 quality read is used to formulate this document. The separate forced-root infeasibility work is not part of this construction.

The reference is the already qualified, finite, strictly increasing-tick graph for each of the 64 original TRAIN schedules: normalized historical physical transition tables plus the TRAIN-fitted decoder reference. The frozen policy model is the true-trained JSON SHA-256 `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`, not the later derived ridge-Q baseline. The encoder, Belief output, transition/decoder tables, public schedules, graph and fees remain fixed. The objective is expected signed fixed-deadline terminal reward minus represented future fees. It is not clipped cumulative-cost NDU, a population decoder claim, real trading profit or an edit-cost-inclusive objective.

Only the three 48-weight Q rows and their three biases may change: 147 binary64 parameters. The other 4,177 of 4,324 actual neural words remain identical. The admissible displacement is `||Delta||_infinity <= 16`, `||Delta||_1 <= 128`, including biases. Matrix payload order and the optimization order of three consecutive `[48 weights, bias]` rows must be mapped explicitly.

## 1. A baseline policy improvement certificate

Let `pi` be the actual native policy of the frozen trained model, including legality and the lowest-action-index tie rule. For a particular environment law `P` compatible with the retained enclosures, its value is

`V_pi(s) = Q_pi(s, pi(s))`.

For a terminal action, `Q_pi` is its fixed reference reward. For a continuation action,

`Q_pi(s,a) = sum_j P(j|s,a) [V_pi(j) - fee(s,a,j)]`.

Every successor has a strictly greater tick. Thus all recursions are finite. Fees are the actual emitted F64 words obtained from the declared represented subtraction of successor and current charges, not an ideal real-number replacement.

From the native probability/endpoint enclosures, independently compute exact rational outer bounds for each `V_pi(s)` and `Q_pi(s,a)`. For nonbaseline actions use

`A_lo(s,a) = Q_lo(s,a) - V_hi(s)`.

This is a sufficient lower bound on `A_pi(s,a) = Q_pi(s,a)-V_pi(s)` for every consistent law. No subtraction of intervals is needed for the baseline action: `A_pi(s,pi(s)) = 0` exactly by identity. If both actions are terminal, the predeclared common-posterior signed-reward difference may replace the independent subtraction; it must be derived from the same endpoint interval, not a new fitted law.

Define

`S(s) = {pi(s)} union {a legal: A_lo(s,a) >= 0}`.

An action whose interval straddles zero is not certified safe unless it is the baseline action. If a new policy `mu` chooses an action in `S(s)` at every state, then

`V_mu(s) >= V_pi(s)`

at every enumerated state. Proof is by backward induction. Terminal choices satisfy the advantage inequality directly. For a continuation choice, assuming the inequality at every child gives

`Q_mu(s,mu(s)) >= Q_pi(s,mu(s)) >= V_pi(s)`.

The same reasoning applies pointwise to every compatible environment law. Treating the individual probability boxes as independent enlarges the uncertainty family and is conservative; no independence of the actual CTMC table errors is asserted.

If a particular TRAIN root `r` is forced to choose an action `a_star` with `A_lo(r,a_star) = g > 0`, the same induction gives

`V_mu(r)-V_pi(r) >= g`.

All other roots remain nonnegative, so the equal-weight mean of the 64 root gains is at least `g/64`. This is an improvement guarantee for this finite reference cohort. No unvisited-state deletion, fresh64 generalization or unknown market law is inferred.

## 2. Native scores and a linear sufficient class

Actual score indices are

| Index | Native score | Editable |
|---:|---|---|
| 0 | `0` | no |
| 1, 2, 3 | the three affine Q outputs | yes |
| 4 | actual F64 `1 - 2*sigmoid(belief_logit)` | no |
| 5 | actual F64 `2*sigmoid(belief_logit) - 1` | no |

For each actual emitted hidden vector `h_s`, append the bias coordinate `1` to obtain `x_s`. Its 49 coordinates are exact rationals represented by the fixed binary64 words. Let `theta` contain the three editable affine rows. Write the ideal real-arithmetic score as

`f_a(s,theta) = k_a(s) + r_a(s)^T theta`.

For a Q action, `r_a` places `x_s` in its own 49-coordinate block and `k_a=0`. For a fixed terminal action, `r_a=0` and `k_a` is the exact rational of its observed native F64 score. Thus nonlinear Belief evaluation is not reapproximated.

For each unsafe legal action `a not in S(s)`, require the new native score of the baseline action to dominate it. A sufficient linear condition is

`f_pi(s,theta) - f_a(s,theta) >= delta + n_Q(s,pi,a)*E`,

where `delta=2^-20`, `n_Q` counts the editable Q scores among the two distinct actions, and `E` bounds the absolute native rounding error of one affine score. Then the native difference is at least `delta > 0`; an unsafe action cannot be the global argmax. Safe actions may reorder freely. This is a single convex polytope, not an enumeration of all possible safe action tables.

**Fixed terminal comparisons are different.** If both compared scores are immutable, verify their actual native lexicographic order `(score, -action_index)` directly. If the desired winner already wins that comparison, no positive-margin row is added. This preserves legal exact ties such as STOP/CALL/PUT at zero. If the immutable order is incompatible, the requested class is rejected. Merely demanding a positive real gap between two immutable tied scores would falsely reject a behavior that native tie-breaking already guarantees.

The root target `a_star` must additionally dominate every other legal action, not only unsafe actions. A Q-only edit can select a terminal root target only when it is the existing best fixed terminal under the same lexicographic order. Variable comparisons receive the same conservative rounding allowance and positive margin. These constraints force the chosen positive-advantage action itself.

For a desired winner `w` and opponent `a`, with displacement `Delta = theta - theta_0`, the exact row is

`(r_a-r_w)^T Delta <= f_w(s,theta_0)-f_a(s,theta_0)-margin-n_Q*E`.

The numerical LP uses `margin=2*delta`. Acceptance of the serialized candidate uses the original `margin=delta`. These are fixed before a solve. Extra internal margin is not permission to relax the final specification or retry after a result.

The sufficient polytope need not contain the baseline parameters: the baseline policy may have tiny or tied score gaps. Its infeasibility would therefore mean only that this fixed strict-margin sufficient class and the selected improvement target are infeasible under the stated budget. It would not mean that no safe edit, no useful Q edit, or no better representation exists.

## 3. Explicit binary64 allowance for this budget

The actual trained Q coefficient maximum is the exact rational

`6162942568386845 / 18014398509481984`, approximately `0.3421120369432787`.

Hence the exact displacement bound `16` implies every candidate Q coefficient has absolute value less than `17`. All 29,215 cached hidden vectors were independently checked finite with each coordinate in `[-1,1]` in the preceding TRAIN64 audit.

The actual compiled source has 48 products, an explicit left-to-right sum starting at zero, and addition of the bias last, without a scale or clip. Its ROG source SHA-256 is `eb8c2b9bea955f105fde7b9363dcb34c45c37c3e65ce1d64618f85f7e903a1c2`. A conservative 97-operation bound is

`E_exact = ((1+u)^97 - 1) * (49*M + eta/u)`,

with `u=2^-52`, `M=17`, and `eta=(M+1)*2^-1022`. The absolute underflow allowance is deliberately larger than a binary64 subnormal quantum and covers the stated flush/subnormal allowance; overflow is excluded by the same magnitude bound. This bound does not require a claimed global property of every platform's tanh: it uses the already emitted, checked hidden words.

Exact rational evaluation gives `E_exact` approximately `1.7941426122547645e-11`, strictly below

`E = 2^-35 = 2.9103830456733704e-11`.

`PARAMETER_DOMAIN_DRAFT.json` retains the exact arithmetic. Final qualification must again verify the actual candidate budget, finite words, fixed hidden-score source path and unchanged encoder/Belief; otherwise the bound does not apply. Two variable score comparisons consume `2*E`, one variable versus fixed comparison consumes `E`.

## 4. What the optimization can and cannot establish

Use one numerical LP to propose a minimum-L1 displacement, with auxiliary variables `t_i >= Delta_i`, `t_i >= -Delta_i`, `0 <= t_i <= 16`, and `sum t_i <= 128`. Minimize `sum t_i`. A numerical optimum is not an exact global-minimum certificate, and L1 minimization is not a proof of minimum L0 support.

After serializing the candidate, reconstruct every actual displacement from its F64 words. Exact Fraction arithmetic must check all final constraints, the L1/Linf budgets, candidate admission and all protected bytes/fields. No solver status replaces this gate. A fixed candidate that passes still requires one complete native TRAIN64 comparison with the immutable qualified reader, plus independent cached-action membership and DP checks. Any mismatch, negative value, unresolved required native retention gate, or resource failure remains a failed qualification. Do not silently change the target, margin, safe sets, or graph.

The proof explains a constructive route around the already proved obstruction to a full optimal action map: it asks only for policy improvement. It does not assert in advance that this particular polytope will have a feasible point or that this particular experiment will improve a root.
