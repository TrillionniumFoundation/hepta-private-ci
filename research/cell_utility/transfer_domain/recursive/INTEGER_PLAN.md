# Protect scores on the grid that will actually be served

The soft and hard experiments already exposed all observations. The real
null-space update preserves the stored source rows before rounding but
the independently rounded parameters do not. Build a rational basis of
the null space of the original binary anchor design from its exact integer
Gram. Multiply each column by its least positive denominator, checking
integer cancellation in the original 7,725 rows. Solve the same hard
edit in those coordinates, rounding only the free coefficients before
applying the basis. Add the original Q24 parent without re-quantizing.
No integer optimality claim. Prove a distribution-free score perturbation
bound for bounded binary inputs using the basis and a data-specific
maximum over this evaluation set. Require exact old-score preservation on
all 76 prefixes of the original rows, measure impacts on the 55 held-out
old tasks including previously unrepresented inputs, and measure the
price of preservation on the 38 telecom tasks for each assistant source.
Always report old-action changes separately from old-score changes.

Compare to two choices with explicit routing. An oracle interface that
knows the domain uses the unmodified old model in old domains and the
unchanged soft model for telecom. A support-only gate uses the old score
when the binary input annihilates the exact edit basis, otherwise it uses
the soft model. It may not inspect any task, source or teacher metadata.
Compare to a membership gate that routes to source only on exact old
feature rows. For all policies report task-level paired final Brier and
hit versus the original, counts of rows sent to soft, the same
constraints per old/new comparison as the previous experiment where
applicable, and deployment information and compute cost. No automatic
permission. For ambiguous routing, count states and observations shared
across domains, and show the impossibility of a universal score function
matching both models when their prescribed decisions conflict at one
such state. All gates use fixed input features, never inferred consent.
