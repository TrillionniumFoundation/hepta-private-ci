# Global lower objective for continuous policies and integer decisions

The [directional program](MIXTURE.md) has produced two no-trade cases
under the strongest requirements and one under the intermediate requirement.
Test whether a finite step oriented toward the actual objective can improve
these cases, as well as the other 23 or 22 networks. Retain all 72 comparisons.
The 24 models, empirical training laws, observation set, fees, original
comparator, both utility criteria and loss weights stay fixed. No data from
the other three panels for the choice, no use of the nine-person study.

Construct **fixed**, policy-independent enclosures for each conditional
value over the whole legal two-pair domain and all allowed common mixtures.
Take the extremal slope ratios in those intervals. Use their superadditive
minimum to propagate a lower difference. This defines a conservative
objective on the full 328-dimensional polytope. Prove concavity of that
objective, build affine upper supports, and use their intersection and
nonnegative dual multipliers to upper bound its maximum. The relaxed
maximum applies to integer settlement as well. This bounds the maximum of
the fixed-envelope guarantee, not the best actual utility under the worst
law. Neither tightness of the guarantee nor optimizer uniqueness is assumed.

Use each network's full slate of three registered constraints. Include
the previous settled solution in the candidates and keep its original
post-settlement guarantee as a floor. Report separately the best lower
objective with fixed slopes and the best ex-post bound using the narrower
intervals of the two realized books. Never subtract the latter from an
upper bound on a different objective. Include all-on, previous choice and
all new legal integer candidates, verify each bound after rounding, and use
the highest a posteriori guarantee, with ties to the original choice.
Retain the same 1e-10 minimum for changes. Use deterministic computations,
track the number of supports, residual gap and failures for every problem.
Stop each search after at most 96 support iterations or an upper to lower
gap below max(5e-9,0.02 * upper). Include uncertified approximations in
the reports. Do not interpret the iteration budget as a proof of optimality.

As before, freeze first, then replay the four panels and random mixtures
of these empirical training laws. Include harm by head and by participant
and compare to the first-order methods. No use of scores to authorize a
service change.
