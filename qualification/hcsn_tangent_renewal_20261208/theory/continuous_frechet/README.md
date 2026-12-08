# Continuum differentiability with positive transmission delay

## What is established

`THEORY.md` proves finite-horizon continuous Frechet differentiability of the
**complete continuum population solution** in a declared compatible data
chart. This addresses a different question from the already verified
derivative of a finite-volume program.

The fixed model has zero-drift active diffusion, reflection at a fixed upper
endpoint, a guarded moving absorbing endpoint, an absolute reset position,
positive refractory time and a separate positive transmission delay. Diffusion,
geometry and both delays are fixed in this theorem. The differentiated inputs
include initial coordinate and mass density, compatible continuous history,
continuous external controller forcing, baseline, B, W and positive tau.

The output norms are C1 in time for coordinate and boundary, C in time for
flux, C(time;L1(physical space)) for the complete zero-extended density, and
C(time,age) for refractory density. The initial reference mass profile has a
fixed finite partition with C1 regularity on each piece and compatible endpoint
traces. A signed open data chart is used before restricting to physical
nonnegative normalized states.

The derivative is bounded on a neighborhood at every fixed finite horizon.
No bound is uniform as transmission delay decreases to zero, time grows
without bound, or a stationary branch approaches a fold. No derivative with
respect to the delays, diffusion or geometry is supplied by this theorem.

## Why the singular terms are controlled

For the reflected Volterra kernel, put v=t-s, z=b(t)-b(s),
r=b(t)+b(s)-2L and F(v,x)=x*G_D(v,x)/v. Its shape derivative is

\[
DK_b[h]=F_x(v,z)[h(t)-h(s)]+F_x(v,r)[h(t)+h(s)].
\]

The first term's apparent v^(-3/2) singularity is multiplied by
h(t)-h(s)=O(v), giving an integrable v^(-1/2) bound. The reflected image
remains a positive distance from the boundary and has an exponential
short-time bound. Uniform quadratic kernel remainders establish operator-norm
differentiability; a formal derivative alone would not suffice.

Varying the initial boundary requires a second cancellation. In initial mass
coordinates z0(x)=b0+(L-b0)x, the direct Gaussian shape increment is

\[
h(t)-h(0)(1-x)=[h(t)-h(0)]+h(0)x.
\]

The first bracket is O(t), and the initial profile itself is O(x) at the
absorbing endpoint. These factors control both the first derivative and its
uniform Taylor remainder down to t=0. The resulting initial flux derivative
is exactly the differentiated history-compatibility condition, including
the term from the changing initial interval length.

The bounded Volterra inverse then supplies the complete flux tangent. Positive
transmission and refractory delays allow a finite method of steps: each
controller tangent ODE and subsequent flux tangent are solved using known
earlier history. Finite composition proves the full Frechet claim.

For density, the derivative is an explicit differentiated heat-potential
formula. A short-time split bounds its remainder by
O(epsilon^2 log(1/epsilon)), which is o(epsilon). A uniform spatial derivative
is deliberately not claimed: a moving absorbing boundary can give the
Eulerian density tangent a jump, and ALE coordinates can move a reset kink.

These details are in equations F13-F26. They support a continuum chain rule
for bounded smooth same-generator readouts such as the admitted frozen C/h
channels. They do not turn those channels into true nonstationary future
value functions or make the complete density/history finite-dimensional.

## Scope of the continuous reverse formula

The proof gives the complete forward tangent, including the tau term
-dot(tau)*qprime in the controller variation and both delayed-flux paths.
For the prescribed-boundary, prescribed-source Volterra block, it also gives
an exact reverse-Volterra adjoint for losses integral a(t)J(t)dt. The singular
boundary difference must be retained in that adjoint pairing.

That block is not advertised as a fully implemented closed-loop continuum
adjoint. A full reverse implementation must also transpose the controller,
method-of-steps composition and history shifts. The mathematical Frechet
derivative and its bounded dual action are established without claiming a
numerically evaluated strong-form PDE adjoint.

## The one fixed numerical direction check

`PROTOCOL.json` was frozen after writing the analytic proof draft and before
running the numerical calculation. Its SHA256 is
`9310791931d6d7ab2051c67bad058b13efeb66104314579c41699e43f3955e10`.
No protocol, grid or epsilon was selected based on the result.

The single case uses D=L=1, reset=0.9, guard (-2,0.8), d=0.3, delta=0.1,
T=1.2 and 384 time intervals. Both delays are exact grid shifts: 96 and 32
steps. The prescribed nonmonotone boundary and direction are

\[
b(t)=-0.7+0.12\sin(2\pi t/T)+0.05t,
\quad h(t)=0.04+0.03t+0.02\sin(3\pi t/T).
\]

The nonzero h(0) exercises the initial-domain cancellation. For every
perturbation, its initial mass profile and constant history are

\[
R_0(x)=A(x-x^2/2),\quad
A=[1/3+dD/(L-b_0)^2]^{-1},\quad
\eta=DA/(L-b_0)^2.
\]

They satisfy initial absorbing/reflecting compatibility and total active plus
refractory mass one exactly in real arithmetic. The forward quadrature uses
analytic integration for the initial heat field, product integration for the
weak Volterra kernel, and a trapezoidal rule for the separated reset source.
It contains the actual shifted J(t-d), including all four refractory periods.
Its tangent differentiates the initial amplitude/history, boundary kernel,
diagonal term, and reset-source history.

The controller uses tau=0.5, beta=-0.2, B=0.1 and W=0.3. Its external forcing
is manufactured from this boundary and flux:

\[
f(t)=\tau q'(t)-\beta-Bb(t)-W\widetilde J(t-\delta)+b(t).
\]

Thus delta is a positive, active history path in the checked forcing chain.
The perturbed forcing is allowed to change with the prescribed family. This
checks a compatible boundary/renewal/manufactured-input graph, not an
independently integrated feedback solver with forcing fixed across epsilon.

All three predeclared central differences are retained:

| Epsilon | Maximum flux derivative error | Maximum forcing derivative error | Forward first-order flux remainder / epsilon |
|---|---:|---:|---:|
| 1e-3 | 1.823e-10 | 3.521e-10 | 4.742e-6 |
| 3e-4 | 1.805e-11 | 3.191e-11 | 1.422e-6 |
| 1e-4 | 7.979e-12 | 5.398e-12 | 4.742e-7 |

Compatibility, normalization, strict positive collocation diagonal, nonmonotone
boundary and the nonzero initial boundary direction all pass their fixed
checks. The local computation took approximately 0.311 seconds after imports.
There was one family, one grid, no restart and no training or dataset access.

This numerical check verifies the written derivative formulas after a fixed
quadrature. It is not a proof of continuum differentiability, an independent
PDE error estimate, a convergence study, or a training-time advantage.

## Files and reproduction

- `THEORY.md`: function spaces, compatible chart, full proof, tangent, density
  derivative, precisely scoped reverse block and primary references.
- `PROTOCOL.json`: the prospective specification of the one numerical check.
- `verify_directional.py`: analytic formula evaluation and fixed directional
  finite differences; no learned model or data access.
- `DIRECTIONAL_RESULT.json`: all base/tangent trajectories, all positive and
  negative perturbation trajectories, checks and source identities.
- `MANIFEST.json`: final identities after independent review.

From this directory, using an output that does not exist:

```bash
python verify_directional.py --output DIRECTIONAL_RECHECK.json
```

NumPy and SciPy are required. The verifier checks the analytic draft identity
recorded by the protocol and refuses to overwrite a result. Existing frozen
population and audio sources are not modified.

Boundary-crossing derivatives and continuous adjoints have established prior
literature. The proof cites the primary Liang--Borovkov paper and Lee's local
heat-potential jump identity, while proving the reflected/reset/controller
composition and compatibility details for this declared model.
