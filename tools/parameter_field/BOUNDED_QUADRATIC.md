# Rebased local boundary summaries

`bounded_quadratic.py` forms local quadratic models in one shared edit coordinate
system, transports stale residuals to a declared current point, merges disjoint
blocks and reports posterior solve-error and true-loss-decrease allowances.
It is a finite-dimensional research implementation, not a production consensus
protocol or proof of population improvement.

## Rebase before merging

For observation block `i`, let `F_i` be its differentiable output map, `y_i` its
target, `c_i` the source point and `c0` the current point. With `J_i=DF_i(c_i)` and
`delta_i=c0-c_i`, the correct rebased right-hand side is

\[
\widetilde r_i=y_i-F_i(c_i)-J_i\delta_i.
\]

If the Jacobian is `L_i`-Lipschitz, its current-point error is at most
`eJ_i=L_i ||delta_i||`, and the residual error at most
`er_i=L_i ||delta_i||^2/2`. Using the stale residual unchanged can reverse an
update even when the Jacobian is constant and `L_i=0`.

With predeclared positive mass `m_i`, form `H_i=m_i J_i.T J_i` and
`b_i=m_i J_i.T rtilde_i`. The stored allowances bound their errors relative to
the **current** exact quadratic. Quantization uses a power-of-two scale and
symmetric integer ranges; elementwise rounding yields a Frobenius allowance.
The leaf payload count models numeric arrays and seven scalar values, excluding
identifiers, wire framing, topology, source-data transfer and candidate broadcast.
It is not measured network traffic. No privacy property follows from summaries.

`merge` requires the same contract, unique observations/owners and exactly the
declared owner coverage. Contract strings are caller-supplied accounting labels;
they do not authenticate model versions or ownership. Ridge regularization is
added **once**, after aggregation. Arbitrary model-coordinate averaging is not
supported.

## Posterior error and decrease

Let the exact regularized system be `H v*=b` with `H >= lambda I`. Let the
aggregate satisfy `||Hhat-H|| <= epsH`, `||bhat-b|| <= epsb`. For any proposal `v`,
including a radially limited one, measure `rho=||Hhat v-bhat||`. Then

\[
\|v-v_*\|\le {\rho+\epsilon_H\|v\|+\epsilon_b\over\lambda},\qquad
q(v)-q(v_*)\le { (\rho+\epsilon_H\|v\|+\epsilon_b)^2\over2\lambda}.
\]

The true quadratic decrease is at least the predicted decrease minus
`epsb*||v|| + epsH*||v||^2/2`. For the actual nonlinear squared-residual objective,
the module additionally subtracts each block's Taylor allowance

\[
{m_iL_i\over2}(\|\widetilde r_i\|+e_{r,i})\|v\|^2
+{m_iL_i\over2}(\|J_i\|+e_{J,i})\|v\|^3
+{m_iL_i^2\over8}\|v\|^4.
\]

The Lipschitz bound must cover both the source-to-current and
current-to-candidate segments. It must be provided independently; this code does
not estimate or verify it. Offset uncertainty cancels in the objective difference
and is therefore not charged twice. Radius clipping proposes a feasible step;
it is not an exact trust-region solution.

## Execution limits

NumPy/BLAS float64 operations are not enclosed by directed interval arithmetic.
`assumptions_verified=False` and `interval_rounding_verified=False` remain explicit.
A positive conditional model margin does not authorize production adoption.
Bounds may conservatively reject an actually improving step. CE/CVaR/NDU require
their own output-to-loss envelopes and fresh model evaluation.

```bash
python -m unittest tools.parameter_field.test_bounded_quadratic -v
```

Tests compare independent exact current quadratics, nonlinear losses, rational
quantization errors, missing/duplicate owner rejection and indefinite solves.
