# Risk compiler for the actual spatially varying birth-death model

Scope: the existing `PhysicalNetwork` active probability generator, with the
original spatial force and reset distribution, held at a constant conditional
drive `u`. This is a local operator compiler. It does not retrain a hidden
representation or certify retention of a recurrent network after changing its
bias. No fresh task evaluation or labels are consumed; no live model is mutated.

Use the FP64 reference arithmetic of the unchanged source `operators.py` and
its actual rate function. Let Q(u) be its killed, column-oriented forward
generator and a(u) its boundary absorption rates. The reset law rho is a
probability distribution over active states. For lambda > 0, compute

    (lambda I - Q(u)^T) h = a(u),   q_lambda(u) = rho^T h.

This is the continuous-generator first-hit transform. It excludes refractory
time before reset and all future recurrence/reset cycles.

The existing stepper uses P=(I-dt Q)^-1 and assigns absorbed mass to the end
of the step. With z=exp(-lambda dt), its exact discrete-step transform is

    h_step = z h_CT((1-z)/dt).

Implement both explicitly named clock modes. Verify the discrete formula
against the independent geometric-series equation

    (I-z P^T) h_step = z dt P^T a.

## Derivative and monotonicity

For the existing Peclet number, dPe/du=-dx/TOP. The Bernoulli function
B(v)=v/expm1(v)=1/integral_0^1 exp(tv)dt has strictly negative derivative.
Thus up'(u)<0 at every nonreflecting edge and down'(u)>0. Set up' at the
reflecting top edge to zero, as for the original up rate.

Differentiate the actual resolvent:

    (lambda I-Q^T) h' = Q'^T h + a'.

Its right side at state i is
up'_i (h_{i+1}-h_i) + down'_i (h_{i-1}-h_i), with h_{-1}=1.
The first-hit transform strictly decreases with starting height: reaching the
next lower state costs a strictly positive time before the same remaining
passage. Both displayed terms are nonnegative and a downward term is strictly
positive. The resolvent is a nonsingular M-matrix with nonnegative inverse.
Consequently every h'_i, and q'_lambda for any reset probability law, is
strictly positive. The discrete formula preserves that monotonicity.

## Compilation gate

The allowed control interval is [-30,30]. Record the reachable endpoint risks.
A target outside them is rejected. An interior scalar target is inverted by
bounded bisection, with a control bracket at most 1e-10 wide and risk residual
at most 2e-10. Record dq/du and inverse sensitivity rather than hiding a flat
response. The result is a parameter proposal bound to the generator identity.

For two ordered discounts, invert the first target and check the second at the
same u. Two individually reachable targets need not lie on the one-control
curve; incompatible pairs are rejected. There is no second freely editable
drift/diffusion parameter in this family.

For the current saturation law u=30*tanh(raw/30), an interior control has
raw=30*atanh(u/30). A bias can be proposed only for an explicitly supplied
frozen raw context excluding that bias. This is not a guarantee over changing
inputs or feedback. Endpoint controls have no finite mathematical raw inverse.
Changing the model geometry after compiler creation invalidates its identity.

After solving in FP64, store the proposed control in FP32. If a reference
bias context is supplied, store both context and bias in FP32 and recompute the
actual FP32 saturation. Re-evaluate risks using the actual FP32 model's rates
and reset masses, with an FP64 resolvent for those stored coefficients. A
post-storage risk residual above 2e-6 rejects the proposal. A stricter caller
budget can reject otherwise valid FP64 solutions. This certifies the stored
generator's risk, not every rounding operation in a future recurrent rollout.

## Predeclared qualification

- Original HCSN force; two clock modes at dt=.025.
- Derivative controls -25,-10,0,10,25; discounts .2 and .8.
- Rate derivative against central differences; risk derivative against central
  differences; verify probability bounds, generator mass loss and residuals.
- Scalar round trips at controls -20,-5,5,20; reject an out-of-range high target.
- A compatible pair from u=5 must reconstruct; a pair assembled from u=0 and
  u=.1 at the two discounts must be rejected even though both components are
  individually reachable.
- Direct implicit-Euler geometric-series comparison; coordinate/bias inversion
  and stale-geometry rejection; confirm source parameters are unchanged.
- One killed first-hit trajectory using the original FP32 `step` at u=5,
  accumulating both discounted event streams until the discounted surviving
  mass is below 1e-8, compared with the stored-coefficient discrete resolvent
  within 3e-6. Refractory entries are zeroed between steps to prevent a second
  event; this tests the first-hit operator, not recurrent firing.
- An intentionally strict post-storage tolerance must reject a rounded
  candidate even if its FP64 root is accurate.
- Verify supplied D/TOP/REFERENCE against source rates at two distinct controls.
  Deliberately wrong constants and an FP32-overflowing bias context must be
  rejected before a proposal is returned.

These are operator qualification tests on the actual released force geometry,
not task-accuracy experiments. No financial-model-to-neuron identity is claimed
beyond the explicitly defined generator and boundary behavior.
