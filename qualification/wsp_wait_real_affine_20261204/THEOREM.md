# Signed terminal comparisons and an exact affine obstruction

Fix the native hidden vector h_i in Q^49 (last coordinate 1), the fixed terminal score T_i, and the strictly unique restricted-oracle target at each of the 50 retained states. The terminal winner is selected from STOP, PUT and CALL with the frozen native B scores; all those scores are constants in this theorem.

The idealized continuation score is q_WAIT(i)=h_i^T w for arbitrary w in R^49. A terminal target requires q_WAIT(i)<=T_i; a WAIT target requires q_WAIT(i)>=T_i. These are necessary weak inequalities regardless of any stricter tie rule. The oracle interval gap above epsilon=2^-20 makes its chosen action necessary for local restricted-oracle regret at most epsilon. Other continuation heads cannot rescue a violation of the comparison between WAIT and the fixed terminal winner.

Let s_i=+1 for terminal targets and s_i=-1 for WAIT targets, A_i=s_i h_i^T, b_i=s_i T_i. If y>=0, 1^T y=1, A^T y=0 and kappa=-b^T y>0, then for every w,
sum_i y_i(A_i w-b_i)=kappa>0.
Thus at least one necessary inequality is violated, in fact max_i(A_i w-b_i)>=kappa. No unrestricted real affine WAIT head can reproduce all selected targets. Consequently no idealized real Q147 policy with this fixed hidden representation and terminal table can reproduce all those targets, even if its other continuation heads are unrestricted.

Because the bias coordinate is 1, exact cancellation also implies that terminal-target and WAIT-target multiplier masses are each 1/2. Their weighted hidden centroids agree, while their required terminal thresholds conflict. This is a property of the chosen affine function class, not proof of an information-theoretic collision or a causal diagnosis of a specific missing feature.

## Relation to the older native-F64 proof

The older row for displacement delta has RHS b_i-A_i w_anchor+E_i, where E_i is a positive native dot-rounding envelope valid for |delta_j|<=16. The present row has RHS b_i for full real weights and no rounding error. The exact anchor shift and E_i identity are rechecked only to establish lineage. An exact-nullspace certificate for the present system is independent of a norm budget within the idealized real-arithmetic class.

This theorem does not say that arbitrary finite-precision weights, overflow, cancellation or rounding discontinuities cannot realize the labels. The old gamma_98 bound is not extrapolated. It also says nothing about whether some labels can be sacrificed for better root return, whether a different encoder/B/nonlinear head works, or whether the frozen reference oracle describes the live market.
