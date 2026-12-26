# Exact dual bound for the fixed Q147 subproblem

Let the pinned original constraints be Cq >= b and let q0 be the pinned 147-word
center. All finite binary64 words are interpreted as exact rational values. The
objective is P(q) = (1/2) ||q-q0||^2. Belief and the selected safe witnesses are
fixed. This is not a claim about optimization over their union, joint196, an
unseen world distribution or the NDU policy objective.

For any multiplier vector lambda >= 0, define

D(lambda) = lambda^T (b-Cq0) - (1/2) ||C^T lambda||^2.

Completing the square in P(x)+lambda^T(b-Cx) gives the unconstrained minimum
D(lambda), attained at x=q0+C^T lambda. For every feasible x, the added
Lagrangian term is nonpositive. Therefore D(lambda) <= P(x) for every feasible
x. This lower bound needs no optimizer-success flag, stationarity assumption,
Slater assumption or accuracy claim for a numerical NNLS routine.

For the unchanged candidate q, direct expansion gives the exact identity

P(q)-D(lambda)
  = (1/2)||q-q0-C^T lambda||^2 + lambda^T(Cq-b).

Both terms are nonnegative when q is feasible and lambda is nonnegative. An
exact verifier must check every original row, including constant rows, and
expand every unselected multiplier to zero. It must use the original b, not
the numerical solver's additional 2^-32 robustness tightening. An infeasible
candidate does not give an upper bound on the feasible optimum.

The diagnostic selects every original row with exact candidate slack at most
2^-24. It neither truncates nor resamples this set. Above the predeclared 2,048
row cap it skips NNLS and leaves the nontrivial-certificate search unresolved.
Otherwise it makes at most one bounded NNLS proposal for
C_active^T lambda ~= q-q0, clamps finite returned words at zero, and interprets
those words exactly. All validation uses the original rational constraints.
Unselected rows have multiplier zero. The zero multiplier is always a valid,
possibly uninformative lower bound D=0; a failed proposal does not prove that a
better dual certificate is unavailable.

If the exact gap is g >= 0, the fixed feasible problem's optimum lies in
[D(lambda),P(q)]. Exact optimality of the candidate follows only when g=0.
For a nonzero gap, the report gives its value rather than assigning an
unregistered near-optimality tolerance.

Because the objective is coercive and strictly convex, a nonempty closed
polyhedron has a unique minimizing point q*. The projection variational
inequality yields P(q)-P(q*) >= (1/2)||q-q*||^2. Hence ||q-q*||^2 <= 2g.
Any decimal square-root bound in the report is rounded outward using integer
arithmetic and then checked by squaring it exactly.

If a separately established remaining Q radius already contains q, it also
contains q*: P(q*) <= P(q). Adding that centered ball does not change this
fixed-polyhedron optimum. This observation neither recomputes the Belief
contribution nor removes the fixed-B/fixed-witness restriction.

The proposed independent checker has no model, random or optimizer imports.
The original candidate bytes and all four input-file identities are checked
before and after the diagnostic. Public outputs contain source, protocol,
proof and scalar results. Original NNLS multipliers and support row indices
are private evidence, not public Git data.
