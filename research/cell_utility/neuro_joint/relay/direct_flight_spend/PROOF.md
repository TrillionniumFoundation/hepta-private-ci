# What does it mean to match expected purchase costs?

Keep the [same feedback game](../direct_flight_tailgame/PROOF.md)
and the exact returned policy of the reply-blind controller. Matching
its spend is one particular contract, not a claim that the optimal
blind strategy or its schedule is unique. Each reply costs eleven
regardless of outcome. Mandatory spending is identical so equality
of expected incremental purchase count is equivalent to equality of
expected service spending. Installation and state signaling are
charged separately.

## Time and outcome

For a law l write N_t for the cumulative number of paid follow-ups
by deployment t and A_t=E_l N_t. Because choices are made before
answering, the expected payment improvement is the sum of

    (A_t−A_(t−1)) ((1+z_t)Y/(2k)−11)

over deployments, using the uniform-exchangeability assumptions of
the original study. Therefore matching every A_t forces equal net
and equal regret on every law. This restriction removes all value
of adaptation on this additive expected-payoff criterion. It does
not imply equality of joint path distributions.

Matching only final A_n suffices on a constant law. On a single
switch after T, the difference in income between two equally costly
policies is exactly (g_before−g_after) times the difference in A_T,
where g is the parenthesized coefficient. Thus any remaining
expected value at matched total spend must come from a timing
difference across the switch. This also gives the necessary and
sufficient condition for equal net at one such switch with distinct
coefficients.

A synthetic counterexample uses four guaranteed-open opportunities,
each with potential income 14. Both policies use the same initial
coin, always buy at 2 and buy exactly once more. One buys at 3.
The other buys at 3 after a success at 2, but waits until 4 after a
failure. Counts coincide even pathwise, yet switching to persistence
after position 3 adds (3−(−4))/2=3.5 expected units for the adaptive
controller. This illustration requires an assured fourth offer.
It is not an archive counterexample under the random gates.

## Exact constraints

Index columns by the 64 target-law pairs. Let r_ij be shifted loss
16 minus joint advantage of policy pair i at column j. Let d_ij be
its expected count minus the selected blind count for j. The primal
chooses a probability mixture minimizing maximum expected loss
subject to all expected d nonpositive (capped), or zero (matched).
Begin with the existing feasible blind distribution as one strategy.
Other pure actions are pairs of continuation trees with the first
choice weighted 2/3 versus 1/3 and second always buying. Conditional
random tapes allow every admissible policy as a mixture of these pairs.

Add 1 to each loss and multiply both loss and deviation matrices
by the common positive denominator D. Maximize the sum of nonnegative
weights under the transposed augmented loss matrix times the weights
at most one, and the transposed signed deviations times the weights
at most zero. Normalize by the optimal positive sum T. This recovers
the desired restricted probability vector with value 1/(TD)−1.
Equality is enforced by both signs of each deviation.

The dual normalized by T is a probability distribution over the loss
columns and nonnegative prices on the signed deviations. The net
price at a matched column may have either sign. A tree's charged
loss is its original shifted loss under the law distribution plus
the inner product of price and deviation. At feasibility this added
term is nonpositive, so the minimum charged loss lower bounds the
optimum constrained loss. Complementarity and equality with a
feasible mixture's maximum loss give an exact optimum. In margin
units these bound directions reverse.

Use the previous fraction-free pivots with zero right sides on the
added restrictions. Omitted count inequalities are checked and the
largest violation added until every required count is feasible.
At a history the existing integer local skip loss is proportional
to reach mass under persistence and take loss to reach mass under
independence. Divide by each known positive per-decision loss to
recover reach probability. Add the weighted price of one attempt
to the take action. Target counts, like oracle offsets, are fixed
for this optimization. Combine the law and charge prices across
profiles at the same history. Backward optimization then gives
the best response to the complete dual. If the restricted value
is larger than its charged loss, add that strategy. Keep the last
bounds after at most 256 offers. Only positive strategy weights
are deployed. Replay real purchases, net and the minimum-state
bank independently of the master solver.

## Cost interpretation

The incumbent and new policies each incur their own cold table
and echo. An additional 16 applies per pair of dedicated writes.
Compare the difference in cold charges to the per-batch criterion
only through the actual number of repeated batches. One attached
selection id and echo cost two bytes if no preagreed product menu
exists. A spare field for history does not provide a free additional
installation. A newly installed table that is smaller can pay less
up front even if its asymptotic quality is unchanged. Such savings
are not evidence that feedback improved the service objective.
