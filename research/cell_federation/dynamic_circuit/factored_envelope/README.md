# Factored row envelopes for finite Neural Circuit families

## Scope

This note gives a mathematical reduction for a fixed finite-dimensional state
and a shared weighted maximum norm. It does not change the existing native
four-cell implementation, execute a model, solve an optimization problem,
or establish a distributed deployment measurement. All numerical envelopes
below are hypotheses to verify against the complete maps.

Let the actual allowed nonnegative gain matrices be A(sigma), of dimension N.
For each row i, retain a finite nonempty set R_i of nonnegative row vectors such
that every actual i-th row lies in conv(R_i). The sets may overapproximate
correlated global configurations. Let w_i > 0 and 0 <= kappa < 1 be fixed for
all versions.

## 1. Common gain checks need only the represented rows

If r dot w <= kappa w_i for every i and every r in R_i, then
A(sigma) w <= kappa w for every allowed global configuration sigma.

Proof. An actual row is a convex combination of represented rows. Its product
with w is the same convex combination of their products, each at most
kappa w_i. Apply this argument independently to every row.

If R_i consists exactly of the attainable i-th rows, these inequalities are
also necessary for that particular shared w and kappa. No independence
between rows is needed: each row inequality is a component of the asserted
global inequality in every configuration where that row occurs. An outer
approximation is sufficient only; failure of an overapproximating test does
not prove instability of the real circuit.

Thus a family with independent local choices need not enumerate the Cartesian
product of all global configurations merely to check this common row
inequality. With already constructed sparse row sets, arithmetic verification
costs O(N + sum_i sum_{r in R_i} nnz(r)) for mathematical sets without duplicates.
For a serialized multiset, include the stored row count or deduplicate it first;
bit complexity also depends on coefficient precision. This count excludes the work needed to
derive R_i from the actual model, route, quantization and domain. A locally
represented set may itself be large, and dense cross-cell dependence remains
dense work.

For a fixed kappa, finding a shared w with w_i >= 1 is a linear feasibility
problem in these represented inequalities. Every strictly positive finite
candidate w can be rescaled to satisfy that normalization. Simultaneously
optimizing kappa and w is not the same linear program. This note performs no
such solve and assumes no exactness of an arbitrary numerical LP return.

## 2. Componentwise error envelopes can retain sparsity

Let b >= 0 be a common additive error bound and suppose an actual synchronous
error sequence satisfies

    0 <= e_(t+1) <= A(sigma_t) e_t + b.

Define the row-envelope map on the complete nonnegative orthant by

    T(e)_i = max_{r in R_i} r dot e + b_i.

It is monotone, and in the norm ||z||_w = max_i |z_i|/w_i,

    ||T(e) - T(f)||_w <= kappa ||e-f||_w.

Proof. For each i, the absolute difference of the two maxima is bounded by
max_r |r dot (e-f)|. Nonnegativity and the common row inequality bound this
by kappa w_i ||e-f||_w. Finite nonempty row sets ensure the maxima exist.
Banach's theorem therefore gives a unique fixed point e_star >= 0.
The actual sequence is bounded above by the corresponding T iterates.

A nonnegative U satisfying every finite inequality

    r dot U + b_i <= U_i  for all i and r in R_i

is a valid supersolution. Then e_star <= U, and for arbitrary e_0 >= 0 and t >= 1,

    e_t <= U + kappa^t ||(e_0-U)_+||_w w.

Proof. Put d=||(e_0-U)_+||_w, so e_0 <= U+d w.
For a >= 0, T(U+a w) <= T(U)+kappa a w <= U+kappa a w.
The initial case is e_0 <= U+d w, stated separately when kappa=0.
Monotonicity gives the displayed bound by induction. Taking the limit of
T iterates started at U gives the fixed-point inequality.

A feasible scalar supersolution always follows from the common gain bound:
take beta=max_i b_i/w_i and U=[beta/(1-kappa)]w.
Solving or tightening the componentwise inequalities may reduce conservatism;
it is not guaranteed to do so on every input and no improvement is measured
here. Iteration started from zero gives increasing lower bounds on e_star,
not safe upper bounds. Exact T iteration started from a verified supersolution
gives decreasing upper bounds. Floating implementation requires outward
rounding and an explicit recheck of every claimed upper inequality.

## 3. Implications and limits for cell-local admission

With fixed w, kappa, dimension, state domain and a correct complete row
dependency map, a candidate can recheck its changed represented rows and
retain unchanged verified rows. A head edit can affect several or all rows
through a state-dependent router; its affected-row closure must be derived
from the actual complete map. A caller's claim that an edit is local is
insufficient.

Reusing gain rows does not by itself preserve a supersolution U. Any changed
additive error component, its derivation domain, or its source assumptions
requires rechecking the corresponding r dot U + b_i <= U_i inequalities.
A prior U can be retained without a new change-specific derivation only when
the retained b already bounds all newly admitted versions uniformly. The
error dependency closure includes changed rows and changed error components.

Changing the weights w or dimension may invalidate prior rows. Cell birth
still needs the separate augmented-matrix inequalities and positive new
weight. Per-version contraction with different norms is insufficient for
arbitrary switching. Source identity, current authority, version clocks,
immutable artifacts and atomic owner publication remain separate obligations.

The recurrence in section 2 is synchronous. Its proof does not remove the
bounded-delay, fairness, parameter-age and moving-target conditions of the
existing asynchronous theorem. Such errors may be substituted into b only
after a valid derivation in the same state space, time index and norm.
No end-to-end latency, training speed, useful-work reward or foundation-model
capability follows from the row-factorization count alone.

## Result

A common positive weight vector converts the gain check into row-local linear
inequalities without requiring global configuration enumeration when suitable
row representations are already available. The same representation supports
a monotone componentwise error map with rigorously distinguishable lower and
upper bounds. This is a constructive scaling direction for the verifier,
not a claim that the present 16-vertex native profile has been replaced.
