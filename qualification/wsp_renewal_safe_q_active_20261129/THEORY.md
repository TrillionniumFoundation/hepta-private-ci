# Dual working-set projection for the frozen Renewal Q147 constraints

Status: new solver source and mathematical controls only. No real checkpoint has
been evaluated by this solver. No production or fresh-world claim follows.

## Exact-arithmetic problem and invariants

The unchanged compiler produces $A x \ge b$. The solver minimizes
$\frac12\|x\|^2$, with dual
$D(\lambda)=b^T\lambda-\frac12\|A^T\lambda\|^2$, $\lambda\ge0$.
This is the minimum displacement in a sufficient policy-safety polyhedron;
it is not unrestricted neural-policy or NDU optimization.

Start at $x=0,\lambda=0$. For independent active rows $A_I$, maintain
$x=A_I^T\lambda_I$, $A_Ix=b_I$, and nonnegative multipliers. Pick an
original violated row with largest violation divided by its Euclidean norm,
using the lowest original row index to break exact floating ties.

For a pending row $a$, solve $A_IA_I^T r=A_Ia$, and put
$z=a-A_I^Tr$. Then $A_Iz=0$ and $a^Tz=\|z\|^2$.
Increase the pending multiplier by $t$, decrease old multipliers by $tr$,
and move $x$ by $tz$. The first dual boundary is
$t_1=\min_{r_j>0}\lambda_j/r_j$; the primal boundary is
$t_2=(b_p-a^Tx)/\|z\|^2$. Use the smaller step.
When an old multiplier reaches zero first, remove that row and continue with
the SAME accumulated pending multiplier. Forgetting it breaks stationarity.

Along this exact-arithmetic segment the dual changes by
$t(b_p-a^Tx)-t^2\|z\|^2/2$, so either bounded step is nondecreasing.
At a feasible complementary stationary point, weak duality gives global
optimality for this convex QP. Strict convexity makes the primal optimizer
unique. This statement is conditional on exact KKT, not on a numerical flag.

## Numerical and refusal boundaries

The implementation solves the Gram equation through an SVD of the active
matrix, avoiding explicitly squaring its condition number. It reprojects the
orthogonal residual once. Active singular values must exceed 1e-10 times
the largest; every update must remain finite and pass a primal/stationarity
consistency check. At most 147 independent rows are intended.

A tiny residual is not accepted as proof of dependence. For supports of at
most 16 rows, rational elimination on the stored binary64 values must prove
the relation exactly. Each input Fraction, normalized pivot division result,
and explicit multiplication/subtraction result is checked against a fixed
4096-bit numerator/denominator cap. Python's internal integer temporaries
remain covered by the process memory/CPU bounds, not a 4096-bit allocator.
Only then is
the primal direction set to zero while a blocking dual row is removed.
Failure, near dependence, larger unsupported dependent supports, no finite
step, and exhausted budgets all abstain. None is an infeasibility proof.
Rational coefficients are rounded for the numerical step; the final policy
check remains necessary.

Every global scan reconstructs the primal point from the full nonnegative
dual vector. Numerical stopping uses the SAME raw violation 1e-10 and gap
1e-9*(1+primal) tests as V1. There are at most 512 global scans, 2048 pivots,
2048 active SVDs, and 147 active rows. The later driver must retain its
original 120 CPU seconds per parent. All attempted scans, dimensions,
pivots, additions/deletions, exact fallback operations and failures are
counted. Degenerate cycling is bounded, not assumed absent.

## Integration and scientific scope

The V3 adapter will keep V2 target selection, every original row/right-hand
side, margins, exact radius, serialization, actual argmax, all-graph Fraction
certificate and quality gate unchanged. It must cold-start; no V2 dual or
candidate warm start is permitted. Any refused parent remains evidence and
has the predeclared KEEP outcome in later confirmation.

This is numerical convex optimization using task-supervised constraints,
with no neural backpropagation or neural-loss gradient. It is not a claim
of zero optimization, zero supervision, or a new active-set algorithm.
The retained original exact dual evaluator can certify a lower bound for
the recorded dyadic halfspaces even when numerical convergence fails.

Primary provenance: D. Goldfarb and A. Idnani, *A numerically stable dual
method for solving strictly convex quadratic programs*, Mathematical
Programming 27 (1983), 1-33, https://doi.org/10.1007/BF02591962 .
The publisher abstract identifies the unconstrained start and dual
factorization approach; its original implementation uses Cholesky/QR.
This small SVD implementation is independently written from the equations
above, not copied from the paper or a third-party solver. It does not
reproduce the full original implementation or its performance claims.

## Review correction before model execution

The initial e110af8 source omitted bit checks on input and normalized pivot
entries. Independent review identified the gap; the corrected implementation
checks every explicit Fraction result. A cap-3 control uses input .75 and 3.5,
whose normalized ratio 14/3 exceeds the cap. No real checkpoint ran before
this correction; the earlier successful mathematical CI is historical only.

A second pre-execution check found that a nonfinite objective could enter the
trace before abstention and break strict-JSON failure saving. Finiteness is now
checked first, with an overflow control that confirms the failure ledger is
serializable. Exact rational operation counters advance before each attempted
operation, including the operation that causes a bit-cap refusal.
