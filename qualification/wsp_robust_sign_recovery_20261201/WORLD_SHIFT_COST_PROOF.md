# Finite-world cost sensitivity

This is a post-hoc sensitivity analysis of the frozen 128 disclosed worlds. It selects no new model or edit. The radius is an assumption, not an estimated confidence radius.

Let g_i >= 0 be the certified root gain of world i, and u_i = 1/n. At least one observed world has g_i = 0 in every condition. For a declared world-law TV radius e, minimize q.g subject to q >= 0, sum(q) = 1 and TV(q,u) <= e.

Removing probability r_i = max(u_i-q_i,0) from positive-gain worlds can reduce the mean by at most sum(r_i*g_i). The constraints imply 0 <= r_i <= 1/n and sum(r_i) <= e. For every t >= 0,

    sum(r_i*g_i) <= e*t + (1/n)*sum(max(g_i-t,0)).

Thus mean(g) - e*t - mean(max(g-t,0)) is a lower bound. Remove mass from the largest g_i first and put it into a zero-gain world. Each donor contributes at most 1/n; stop when the budget is spent or no positive-gain donor remains. The recipient never exceeds mass one. Choose t as the last donor's gain if the budget is exhausted, otherwise zero. The constructed feasible distribution attains the lower bound exactly. The implementation verifies all primal constraints and primal-dual equality with exact rational arithmetic.

The smallest TV radius at which this nonnegative lower envelope becomes zero is the uniform mass of the positive-gain worlds, k/n. It is sufficient to move all their mass to zero-gain worlds; it is necessary because any positive remaining mass on a positive-gain world has positive expectation. If k=0 the radius is zero.

For a uniform additional per-episode cost c in the same utility units, the net lower bound is R_e(g)-c. Strict net improvement requires c < R_e(g); equality certifies only noninferiority. This calculation does not convert seconds, FLOPs or hardware charges into utility, and does not establish a market distribution. Without a restriction on the future world law, the certified gross gain can be zero; positive additional cost is not universally covered.

These costs are incremental relative to KEEP. Offline proof and edit construction costs may require amortization over a stated future episode count. Same-architecture parameter edits and an expanded runtime selector have different inference-cost profiles and must not be assigned the same cost by assumption.
