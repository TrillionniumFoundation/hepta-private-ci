# Adaptive diffusion formula experiments

The local research model supplies three new bounded formulas, representing a
positive diffusion coefficient D, a signed drift b, and a proposed mean
absorption time T on [0,1]. The generator is D times the second derivative plus
b times the first derivative. A stochastic differential equation with noise
coefficient s would have D=s²/2. The absorbing end is zero and the reflecting
end is one. The backward equation and boundary conditions are

    D(x)T''(x) + b(x)T'(x) = -1,     T(0)=0,     T'(1)=0.

`catalog_formula()` returns the precise interface and two examples.
`run_formula(params,seed=0)` accepts a dictionary with optional D, b, T and n.
Defaults are constant unit diffusion, zero drift, the corresponding parabola,
and n=96 coarse intervals. A proposal such as the following changes the actual
dynamics and tests an analytic candidate.

    run_formula({"D":"1+x","b":"0",
                 "T":"x*(1+log(2))-(1+x)*log(1+x)","n":96}, seed=2031)

A proposal can use E(x), normalized original He–Xiong Table I equity, and
L(x), the original finite-maturity risky-bond shortfall from the otherwise
identical nondefaultable bond price, normalized by its value at the wall.
These functions take log safety margins in [0,2]. The price table records
1,025 samples of each and all parameters. The runtime checks its digest and
constructs clamped cubic interpolants, with consistent first and second
derivatives in the candidate residual. The separately replayable asset builder
uses the native scalar reference.

Formulas are interpreted through a small, checked expression tree. It accepts
finite numeric constants of absolute value at most 1,000, x and pi, arithmetic,
literal integer powers between -8 and 8, and the unary functions exp, log,
sqrt, sin, cos, tanh, E, L. Each expression is at most 384 ASCII characters,
90 AST nodes and 16 traversal levels. The runtime computes first and second
derivatives by composing numeric triples. No expression is compiled, evaluated
as Python, or permitted to access Python objects. Arithmetic and conditioning
limits and a 32–256 coarse interval bound are enforced. sqrt and log require
strictly positive arguments bounded away from zero to support finite
derivatives even at the boundaries.

## Two boundary-value solutions

Let A(x) be the integral of b/D from zero to x. Then T'(x) is exp(-A(x))
times the integral of exp(A(y))/D(y) from x to one. Integrating T' from zero
yields the solution. The first solver uses composite trapezoidal quadrature
in each integral. A separate tridiagonal solver centers the drift and
diffusion difference operators, imposes an absorbing row at zero and eliminates
a reflecting ghost point at one. Both solvers run on n and 2n intervals.
Excessive cell Peclet number, extreme integrating-factor ranges, or an observed
relative solver/mesh discrepancy over 1.5% disqualify the trial.

Candidate error is measured against the refined quadrature solution, alongside
the RMS and maximum backward-equation residuals and errors in both boundary
conditions. Residuals use analytic expression-tree derivatives on the entire
fine mesh plus 2n independent off-grid seeded locations. The control is the
zero-drift parabola using the spatially averaged D. The score equals the
reciprocal of 1 plus relative time RMSE, PDE-residual RMS and normalized
boundary error. A numerically feasible but poorly fitting prediction returns
`ok=true, matches=false`, preserving negative evidence. Invalid syntax or an
infeasible coefficient/solver domain returns `ok=false` with a bounded reason.
Phase-space uniqueness beyond the finite checks is a separate mathematical
question. A high numerical score has no effect on production models.

## Result fields

- `candidate.relative_rmse`, `relative_linf`, `ode_rms`, `ode_max`,
  `bc_absorbing`, `bc_reflecting`, `bc_scaled`, `min_time`, `max_time`
  describe the supplied expression. `control` uses the same fields.
- `solver.relative_disagreement`, `integral_refinement` and
  `finite_difference_refinement` are maximum errors divided by the peak
  magnitude of the corresponding fine solution.
- `samples` contains both independently calculated times, the candidate and
  the actual coefficients at 11 grid locations including both endpoints.
  `arrays` records full refined array digests, little-endian binary64.
  The grid is uniformly spaced with endpoints 0 and 1.
- `matches` also requires the fine relative error tolerance, a maximum PDE
  residual of 0.003, normalized boundary error at most 1e-5, and
  nonnegative predicted time up to the stated numerical tolerance.

Run `python -m unittest discover -s tests -p test_formula_lab.py -v` for
the closed solutions, price derivatives, independent off-grid anti-alias
example, repeatability, invalid domains and bounded expression checks.
