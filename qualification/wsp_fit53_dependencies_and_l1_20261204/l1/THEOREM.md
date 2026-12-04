# Exact lower bound for the already fixed Belief edit

This follow-up constructs a mathematical witness for the already serialized
fit53 B49 safety candidate. It does not solve for another model, change any
parameter, rerun the candidate LP, or evaluate another policy. The original
candidate's numeric HiGHS marginals were not retained. This fact is preserved.

Let d denote the 49 coefficient differences from the original head, including
bias. The exact represented hidden vectors and the original acceptance margin
delta=2^-20 define rational inequalities A d <= b. The fixed norm budgets are
||d||_infinity <= M=16 and ||d||_1 <=128. We seek a lower bound on the minimum
L1 modification in this declared linear constraint class, not the minimum
number of changed words or the best policy over all network parameters.

For ANY nonnegative vector y, weak Lagrangian duality gives

    lower(y) = -b^T y - M sum_j max(0, |(A^T y)_j|-1).

Indeed, for every feasible d,

    ||d||_1 >= ||d||_1 + y^T(A d-b)
             >= inf_{|z_j|<=M} [||z||_1 + y^T(A z-b)].

The infimum separates by coordinate. The scalar infimum of |z|+s*z on
[-M,M] is -M*max(0,|s|-1), proving the formula. Dropping the L1<=128
constraint when computing this infimum only enlarges its domain, so the bound
also holds for the original budgeted class. No floating dual feasibility or
strong-duality assumption is needed. In particular, discarding the residual
penalty could produce a false lower bound; it is always included.

Decode every F64 word as an exact dyadic rational. Reconstruct A and b from
the original acceptance domains, not from rounded optimizer RHS values.
Independently bind the stored optimizer matrix to the same hidden vectors and
the separately declared internal 2*delta domains. Exact candidate feasibility
under delta, actual serialized parameter differences, both budgets, the
nonnegative y witness, the bound and the final gap are checked with Python
integers/Fractions. Display floats do not participate in acceptance.

If the unchanged candidate has objective U, then

    lower(y) <= optimum <= U,
    0 <= U-optimum <= U-lower(y).

The real linear class includes its F64-representable members. These inequalities
therefore also bound the minimum L1 cost among F64 candidates satisfying that
same linear envelope. They do not characterize every possible native sigmoid
decision program. The actual accepted candidate's native behavior is covered
by its separate 792-state qualification. A candidate can fail the stricter
internal 2*delta inequalities after F64 serialization; no primal upper bound
for that stricter class is then claimed.

## Fixed witness construction and controls

Before witness search, pin the already disclosed safety candidate, exact linear
system, original solver matrix, original proposal and seal. Identify candidate
nonzero differences exactly. Select only action constraints whose absolute
internal-2*delta slack at that candidate is <=2^-30. Perform one nonnegative
least-squares solve of the stationarity equations on its nonzero coordinates,
with target -sign(d). The resulting nonnegative F64 multipliers are interpreted
exactly. This is only a witness proposal: any residual automatically reduces
the rigorous bound through the formula above. There is no adaptive threshold,
alternate solver, new candidate or native model call.

Report the exact bound and gap regardless of its quality. A predeclared useful
bound has gap <=1/1000 L1 units. This is a retrospective certificate of a fixed
candidate, not a prospective generalization experiment. No test-performance,
NDU cost, financial-return or universal sparse-repair conclusion follows.

Synthetic exact controls cover a tight one-dimensional witness, an imperfect
stationarity witness with mandatory residual cost, the zero witness, a
two-coordinate tight witness, a loose feasible primal, and rejection of
negative multipliers or infeasible primals. They run before the fixed actual
input is read. No floating optimization is involved in these controls.
