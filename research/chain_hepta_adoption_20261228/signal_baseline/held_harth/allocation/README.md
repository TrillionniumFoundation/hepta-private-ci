# Empirical three-task uniform allocation

The two additional inputs to solve.py are trial.json and transfer.json.
Both are aggregate projections. The former has diagnostic.metrics keyed by arm,
each with persons and classes as strings representing exact rates, and time in
seconds. The latter has sports and motion keyed by arm, each with people and
classes, and score_sec. Supply their directory as the sole argument.
The held-out HARTH primary decision is unchanged.

Use all five shared arms S, L, N, V, W, one set of probabilities for all rows.
Require no reduction in the two group minima on each task. Limit the loss to
five percentage points for every individual person or activity. Maximize the
smallest gain among the three subject-weighted means using equal subject weights.
Use a linear expectation model of scoring cost only. Observed times are first
rounded to whole microseconds. A cap of 5 allows 1.05 times the reference on
each task. A null cap omits all cost constraints. No batching or dispatch overhead
is represented.

Eliminate S by substitution. The variables are four shares and the common
lower bound on the gain. Each row has form a x <= b. SciPy identifies a basis.
Rational elimination checks all inequalities and finds nonnegative multipliers
whose combination is precisely the objective normal. Equality of the resulting
upper bound and the feasible objective proves optimality on these observations.
If a verified basis cannot be found, no claim follows. No optimality claim is
made for input-aware routing, future scores or realized random assignments.

On the three fixed panels, gains in percentage points at caps 0, 5, 10, 20,
50 and unconstrained are 0, 0.302184, 0.604367, 1.055429, 1.055429 and 1.055429
after rounding. The 20-percent and unrestricted certificates coincide. The
DSADS class-11 constraint is binding at the unrestricted optimum.
