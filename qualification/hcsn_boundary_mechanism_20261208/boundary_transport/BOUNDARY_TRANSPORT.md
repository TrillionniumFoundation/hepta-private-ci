# Exact boundary transport and its gradient between frozen input blocks

## What is new relative to the repository

The audited branch `research/hcsn-rollover-continuation-20261207-37ba` already
derives the reset QVI, finite renewal count, complete active/refractory state,
and point-active analytic derivatives. Its `FINITE_FLOW_GRAD.md` explicitly
leaves moving-boundary transport and incoming population derivatives open.
This note closes the boundary-interface part under the assumptions below. It
does not replace the full-state requirement, claim an arbitrary continuously
moving-boundary closed form, or turn the CPU quadrature reference into a fused
accelerator kernel.

## 1. Model and event convention

Let the absolute state be Y, the old boundary b, the new boundary b+Delta,
and the fixed absolute reset location a. Old margin is x=Y-b and old reset
margin is g=a-b. Require g-Delta>0. Between interfaces, use the repository's
constant-coefficient process dX=mu dt+sigma dW with sigma>0 and deterministic
refractory duration d>0. Existing refractory units keep their ages. On release,
all units restart at the same fixed absolute a, hence new margin g-Delta.
The interface is instantaneous. An active unit swept by an upward boundary
change fires once immediately and enters refractory age zero. There is no
resurrection of earlier refractory mass when the boundary falls.

If reset destinations are committed separately at event time, or refractory
durations change with input, age alone is insufficient: cohort marks must be
retained. This interface instead fixes the physical reset point and duration.

Write incoming state as active density p(x)dx on x>0 plus optional active
atoms, and refractory age measure q(dalpha) on [0,d). Assume nonnegative
finite mass, with total active plus refractory mass one. The reference's
density callable is a contract supplied by its caller, not a density estimator.

## 2. Exact pushforward, absorbed mass, and mass conservation

Put ell=max(Delta,0). For a continuous incoming active law,

\[
A(\Delta)=\int_0^{\ell}p(x)dx,\qquad
p_\Delta(z)=p(z+\Delta)1_{z>0,\ z+\Delta>0},
\]

\[
q_\Delta=q+A(\Delta)\delta_0,\qquad
N_{\rm interface}=A(\Delta),\qquad g_\Delta=g-\Delta.
\]

Each old active atom (x_i,w_i) with x_i>Delta maps to (x_i-Delta,w_i);
otherwise w_i is added to A. Equality is assigned to the immediate-event side.
The total state mass is unchanged because the removed active mass equals the
new refractory mass. Event count is an accumulated observable, not extra
probability mass.

This map is exact in physical state coordinates. Merely recomputing a scalar
boundary or subtracting Delta from a mean loses A and generally changes the
next block's event law.

## 3. The missing boundary term

For continuously differentiable active test function phi and refractory test
function psi, the transported observable is

\[
J(\Delta)=\int_\ell^\infty p(x)\phi(x-\Delta)dx
 +A(\Delta)\psi(0)+\langle q,\psi\rangle.
\]

For Delta>0, differentiation under an integrable dominating bound and the
Leibniz rule give

\[
J'(\Delta)=-\int_\Delta^\infty p(x)\phi'(x-\Delta)dx
 +p(\Delta)[\psi(0)-\phi(0)]. \tag{1}
\]

For Delta<0 the second term is absent. At Delta=0 the one-sided difference
is p(0)[psi(0)-phi(0)]; it vanishes for absorbing densities with p(0)=0 or
compatible observables phi(0)=psi(0). This is a real boundary contribution,
not something supplied by the implicit derivative of b.

Example: active mass has phi=1, psi=0, so J'=-p(Delta). Differentiating only
the translated values would incorrectly return zero. Total probability has
phi=psi=1, so its derivative is zero as required.

For a tangent of the incoming density and refractory measure, the complete
weak tangent is obtained by adding

\[
\int_\ell^\infty \dot p(x)\phi(x-\Delta)dx
+\int_0^\ell\dot p(x)\psi(0)dx+\langle\dot q,\psi\rangle
\]

to dot(Delta) times (1), with the corresponding atom contributions. This
provides the interface chain rule when the incoming law itself depends on
earlier blocks. It must not be replaced by a derivative holding that law fixed.

## 4. Exact next-block count and cancellation for a compatible observable

Use the previously derived finite renewal kernel

\[
M_h(x;g)=\sum_{k\ge0}F(h-kd;x+kg),\qquad M_h=0\quad(h\le0),
\]

for positive starting margin x. Here F is the first-passage CDF and only terms
with h-kd>0 contribute. For h>0, the limit at zero margin is

\[
M_h(0;g)=1+M_{h-d}(g;g). \tag{2}
\]

Indeed, the k=0 first hit is immediate, and reindexing the remaining terms
gives the delayed reset process. Define

\[
K_\Delta=1+M_{h-d}(g_\Delta;g_\Delta).
\]

Including interface events, the total expected new count is

\[
\mathcal M(\Delta,h)=A(\Delta)K_\Delta
+\int_\ell^\infty p(x)M_h(x-\Delta;g_\Delta)dx
+\int_{[0,d)}M_{h-d+\alpha}(g_\Delta;g_\Delta)q(d\alpha).
\tag{3}
\]

All existing age atoms must remain in the last integral. Surviving active atoms
add their own M terms; crossed atoms contribute through A.

Write M_x and M_g for derivatives in its first and reset margins. Away from
active atom crossings, h>0 gives

\[
\partial_\Delta\mathcal M=
-A(\Delta)(M_x+M_g)_{h-d}(g_\Delta;g_\Delta)
-\int_\ell^\infty p(x)(M_x+M_g)_h(x-\Delta;g_\Delta)dx
-\int_{[0,d)}(M_x+M_g)_{h-d+\alpha}(g_\Delta;g_\Delta)q(d\alpha).
\tag{4}
\]

The apparent extra Leibniz term
p(Delta)[K_Delta-M_h(0;g_Delta)] vanishes exactly by (2). This cancellation
depends on counting the interface event and using the same reset convention.
For future counts excluding the immediate event, the derivative instead
contains -p(Delta). At h=0 the answer is simply A and its derivative; (4)
uses positive-time smoothing and must not be substituted at h=0.

The kernel derivatives come from the existing exact F derivatives:
M_x=sum F_x and M_g=sum k F_x. Thus a boundary shift differentiates both the
current margin and the physical reset margin. Forgetting the latter term
changes the model to one whose absolute reset location tracks its boundary.

## 5. Atoms and derivative limits

If Delta crosses an active atom, A has a jump. At positive h, total count (3)
is continuous by (2), but its one-sided derivatives generally differ. The
reference refuses a classical derivative exactly at such an atom rather than
returning zero. If a newly created refractory atom is differentiated in delay
or observation time at its release surface, its refractory mass also jumps;
the smooth count kernel does not remove that state-observable discontinuity.

There is a separate density corner at Delta=0 when p(0)>0: immediate absorbed
mass has left derivative zero and right derivative p(0). The transport marks
this derivative undefined. Compatible total counts at h>0 remain differentiable
by (2); the implementation distinguishes that observable from instantaneous
absorbed mass. An exponential incoming density with p(0)=0.7 is included as a
regression. Its positive-time derivative is 0.9225462749, agreeing with a
centered difference within 2.1e-8. At this C1 interface second derivatives
can differ, so centered finite differences need not converge quadratically.

The reference refuses nonfinite parameters, unrepresentable diffusion
variance or standardized arguments, and renewal sums beyond 100,000 terms.
These are numerical evaluation limits, not changes to the mathematical law.
The reflected CDF term uses erfcx and its shared Gaussian exponent to avoid
cancellation of enormous logarithms. Eight invalid or unrepresentable inputs
are explicitly checked to raise errors rather than return NaN.

This work gives a full-state, differentiable interface for regular densities
and separates singular atom cases. Arbitrary time-varying drift, moving
boundaries inside a block, changing refractory contracts, and approximation
error from finite density representation require their own solvers and checks.

## 6. Reproduction and observed checks

Run `python validate_boundary_transport.py` with NumPy/SciPy installed. The
experiment uses active density 0.6*4*x*exp(-2x), an active atom of mass 0.1,
uniform refractory-age density of mass 0.2, and a refractory-age atom of mass
0.1. These are a controlled state-law witness, not a trained model or a task
performance benchmark. Five shifts include a falling boundary, no movement,
and rising boundaries on both sides of the active atom.

Observed maximum total-mass residual was below printed FP64 resolution;
the analytical absorbed-mass discrepancy was 5.56e-17. Centered finite
differences agreed with (4) to 3.09e-9 absolute error. The non-cancelling
active-mass derivative in (1) agreed to 2.06e-11. At the active atom, the
reference refused a classical derivative and resolved one-sided total-count
slopes about 1.29032 and 1.14939.

An additional independent check samples exact inverse-Gaussian inter-event
times for the declared negative drift, without a time grid and without using
the CDF or its derivatives. Each of four boundary shifts uses 200,000 complete
renewal trajectories from the same declared density-and-atoms mixture. The
four sample mean counts differ from (3) by 0.324, 0.124, 0.900, and 0.156
pooled standard errors. Fixed cohort proportions make that pooled standard
error conservative. This check tests count semantics and reset timing
independently of the analytic-gradient implementation; it is not a training
benchmark. Results, model parameters, and checks are stored in
`boundary_transport_results.json`.

No accelerator, language, image, video, or multimodal-model speed/quality
claim follows from this qualification.
