# Qualification protocol — fixed before executing the family checks

Date: 2026-12-08. This is a new directory; the uploaded p=2 neural network,
earlier p=2 risk module, and their results remain unchanged.

## Scope

Verify f_p(H)=1-(1-H)^p at p=2, 2.5, 3, 5 under the same Brownian
generator, fixed physical reset, and refractory contract. Verify the
analytic family, source semantics, shared QVI, parameter gradients, and
known regularity limitation. This is not a learning-speed experiment.

## Fixed cases and independent comparisons

- Four base-QVI contracts cover negative/zero/positive drift, positive/zero
  delay with positive gap, and release into the stopping region. Two extra
  fixed-policy contracts put reset exactly on/below the boundary.
- For all six contracts and four shapes: true first-passage-density
  quadrature plus killed-Green source integration, then renewal using
  delta*H(a). Candidate f_p is never substituted for H in the renewal.
- Candidate source uses elementary expm1/Taylor formulas. Independent
  quadrature source uses the incomplete-beta identity for f-H*f'.
- Check positive source, value matching, active PDE, C1 contact, bounded
  value gradients and the p=2 reduction to the already verified module.
- Centered finite differences at 1e-4,1e-5,1e-6 for state/boundary/shape;
  the p=2 endpoint uses a second-order forward difference in p. Contact
  a=b is isolated as a C1 limit rather than assuming C2 convergence.
- Check shared-QVI residuals and integral objective evaluation for three
  nonnegative penalties (0,.25,1.5), with base b and source held fixed
  as the penalty varies. The lambda derivative is -R.
- Preserve negative controls: unnormalized source loses smooth fit;
  f_p is not the first-hit transform or pure discounted event count;
  source at p=2 in the stopping region is not continuous in p.
- Reject p<2, invalid zero-delay reset, nonfinite input, and a violated
  caller-specified normalization floor.

## Gates

- All scaled risk-value and scalarized-objective integral errors <1e-8.
- Scaled active PDE and value-matching residuals <1e-10.
- Shared-QVI positive/complementarity violations <1e-9.
- Value and source derivative scaled finite-difference errors at 1e-5
  <2e-5 on their declared differentiability domains.
- p=2 scaled value/first-gradient differences from the existing module
  <1e-12; all explicitly invalid contracts rejected.
- C1 and non-C1 contact behavior is recorded against its proved limit;
  no stronger source regularity gate is silently imposed.

Record source hashes, all failures, and timing only as execution context.
An initial failed qualification is retained before making any correction.
