# Ordering without solving a fixed point per class

This is a post hoc algebraic check suggested by the archived class gains, following the first archive audit. The saved affine scores were already reconstructed independently from the inputs to within 3.13e-13. There is no fitting, tuning or performance selection. Use all eight FY and QP models, all 10,992 inputs and all 45 unordered class pairs. The archived normalized equilibrium scores are read only for comparisons after pair predictions. Compare all signs, top-1 and a nine-match tournament. Count candidates needing an interior analytic comparison. A local numerical guard flags absolute endpoint differences or crossing-response residuals at most 1e-11. Report all flagged pairs, mismatches and ties, even when other checks succeed. These guards are sensitivity diagnostics, not interval-arithmetic guarantees. No latency or generalization claim.

Fix an input, holding its x, U and N channel functions constant across classes. Write
`t_j(v) = a_j + u_E B_E(v) + u_Nj B_N(v)`,
`F_j(v)=v-sigmoid(t_j(v))`. On this domain F_j is strictly increasing since the response is a contraction. For every i, j, v_i > v_j iff F_i(v_j) < 0 iff t_i(v_j) > t_j(v_j). Equal class gains imply that the ranking is exactly the affine ranking for the trained weights. Equality of gains does not imply equality of separately trained heads.

For a shared E gain only, write Δa=a_i-a_j and Δu=u_Ni-u_Nj. Then Δ(v)=Δa+Δu B_N(v) is monotone because
`B_N(v)=-s_N exp(-gamma*x) exp(gamma*c)/(1-T exp(gamma*c))`
and c decreases with v. Here `T=exp(-r*tau-gamma*reset)` and `K(c)=L+d v`. Equal signs of Δ at 0 and 1 settle the ordering, including a tie if both vanish. Otherwise the crossing satisfies
`t=Δa/(Δu s_N exp(-gamma*x))`,
`c*=log(t/(1+Tt))/gamma`,
`v*=(K(c*)-L)/d`.
At the crossing the sign of v_j-v* equals the sign of sigmoid(t_j(v*))-v*. Thus
`sign(v_i-v_j)=sign(Δu) sign(sigmoid(t_j(v*))-v*)`.
The sigmoid is evaluated once at the crossing. K is anchored at the low-cost end using its four exponential terms. No fixed-point solve or inverse cost solve is needed. A deterministic tournament starts at class 0, then visits 1 through 9, keeping the lower index on ties.

Counting interior branch evaluations in the tournament is a structural operation count from the comparison matrix. The verification code deliberately evaluates all 45 pairs and checks all orders. The result covers only inference of ordering with a shared E gain and these scalar fields. Brier scores, the boundary values fed into later layers and continuous training gradients can still require the equilibrium response.
