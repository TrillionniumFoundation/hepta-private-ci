# Convergence of values and sensitivities through C1 phase contacts

## Model, numerical map and scope

This note concerns the already specified single-cell moving-phase system
in [moving.py](../fixed_upper_moving_phase_20261222/moving.py):

\[
 \dot x=u-\kappa x-Ac(x;b(t))-Bp(x;b(t))-v,\qquad
 \dot v=\epsilon(x-\gamma v),
\]
\[
 b(t)=b_0+[1-e^{-\lambda_b t}][\beta(K)-b_0].
\]

The physical H, field family, initial state, held controls (u,K) and
macro duration T are fixed. Only the number N of x/v RK4 substeps changes,
with h=T/N. This study does not change the control-hold clock, freeze
a different boundary law, or replace the model by a simultaneous
continuous multilayer system.

Let \(\theta=(x_0,v_0,b_0,u,K)\). The observed endpoint vector is
\((x_T,v_T,b_T,c_T,p_T,x_T-b_T,b_T)\), as in the earlier qualification.
The Jacobian includes all five initial-state/control coordinates.

The previously demonstrated fourth-order convergence was on a path
that stayed inside the analytic channel region. The constant endpoint
extensions are C1, and are generally not C2. A separate argument and
experiment are required when a trajectory crosses x=b(t) or x=H.

## 1. Regularity available on a finite admissible region

Take a compact parameter neighborhood with positive compatible K,
finite bounded controls and initial states, and b values strictly below R.
The exact boundary flow is smooth in t and the parameters. The continuous
energy and invariant-b arguments in
[the moving theory](../fixed_upper_moving_phase_20261222/THEORY.md)
give a bounded state region on every finite T.

The interior scalar fields are analytic and have bounded derivatives of
every fixed order on that compact region, including their one-sided
endpoint limits. Their lower and upper constant extensions match their
values and all first (x,b) derivatives. Second derivatives can jump, but
remain bounded on each side. Thus the extended fields are C1 with
locally Lipschitz first derivatives: C1,1.

After eliminating b(t), write the two-state nonautonomous field as
\(f(t,w,\theta)\), where \(w=(x,v)\). On the finite region it is C1,1
in its relevant state/time/parameter arguments. This assertion concerns
the real-arithmetic field; it is not a floating-point global-range claim.

The sensitivity matrix \(S=\partial_\theta w\) solves

\[
 \dot S=f_w S+f_\theta. \tag{1}
\]

The initial S has the identity in the x0/v0 columns and zeros elsewhere.
The separate exact b derivative is appended at the endpoint.

There is no state reset or discontinuity of f at a contact. Indeed f_w
and f_theta are continuous too. S remains continuous through the contact
and obeys the same ordinary variational equation. No jump matrix or
surrogate step-function derivative is inserted.

## 2. RK4 differentiation equals RK4 on the variational system

Each RK4 stage uses the exact b(t_j), with its exact b0/K partials.
Differentiating the stage-state constructions gives the stage version
of (1), using the same stage w and time. Therefore the saved-stage
analytic VJP is the transpose of the forward RK4 sensitivity map.

Equivalently, differentiating the finite algorithm is the same as
applying RK4 to the augmented system

\[
 Y=(w,S),\qquad
 \dot Y=G(t,Y,\theta)=(f,\ f_wS+f_\theta). \tag{2}
\]

This is an identity for the defined discrete map, not a claim that its
sensitivity already equals the continuous sensitivity at a coarse h.

Since f is C1,1, the augmented G is locally Lipschitz on bounded S
regions. The linear-in-S variational equation gives uniform finite-T
bounds for exact sensitivities. The discrete stage recurrences give
corresponding finite-T bounds for sufficiently small h, by a
\(1+Ch\) recurrence and discrete Gronwall.

## 3. Conservative global rates without assuming isolated contacts

Under the compactness and C1,1 conditions above, Taylor's first-derivative
formula for f has an O(h²) remainder on O(h) stage displacements.
Both the exact state solution and RK4 therefore have the expansion

\[
 w(t+h)=w+h f+\tfrac12 h^2(f_t+f_wf)+O(h^3).
\]

This gives a uniform O(h³) local state defect, including contact steps.
The step map has a Lipschitz bound \(1+Ch\). Summing O(T/h) defects
gives

\[
 \max_n\|w_n-w(t_n)\|=O(h^2). \tag{3}
\]

For the augmented system G, local Lipschitz regularity alone gives the
first-order consistent expansion \(Y+hG+O(h^2)\). RK4 and the exact
augmented solution share that expansion. Thus a conservative global
sensitivity estimate is

\[
 \max_n\|S_n-S(t_n)\|=O(h). \tag{4}
\]

These are sufficient bounds, not claims that either order is attained.
They do not require a fourth derivative through the extension seam.

The endpoint observation O is C1,1. Its value difference is bounded by
a constant times the state difference. For its Jacobian,

\[
 \|O_w(w_N)S_N-O_w(w_T)S_T\|
 \le C\|S_N-S_T\|+C\|w_N-w_T\|\,\|S_T\|.
\]

Appending exact b and its parameter derivatives has the same property.
Consequently the same conservative orders apply to the recorded full
endpoint values and Jacobians.

## 4. Sharper sufficient bounds for finitely many transverse crossings

Assume additionally that the exact trajectory has finitely many
contacts, each transversal:

\[
 \left|\frac{d}{dt}[x-b(t)]\right|>0
 \quad\hbox{or}\quad |\dot x|>0
\]

at its corresponding lower or upper contact. On a sufficiently small
neighborhood of each crossing, the speed stays bounded away from zero.

Designate a fixed-width O(h) time neighborhood of each contact as
exceptional. Only O(1) steps are exceptional as h tends to zero.
The neighborhood can include adjacent steps whose internal RK stages
might cross the seam even when the exact step endpoints do not.
Transversality and the O(h²) stage-state discrepancy ensure that
sufficiently distant steps use one analytic field branch throughout.

On each nonexceptional step, the analytic one-sided field has uniform
derivative bounds. Ordinary RK4 local defects for both w and the
augmented Y are O(h⁵). On exceptional steps retain the bounds already
proved: O(h³) for w and O(h²) for Y. Stability then gives

\[
 \|w_N-w_T\|\le C[O(h^{-1})h^5+O(1)h^3]=O(h^3), \tag{5}
\]
\[
 \|S_N-S_T\|\le C[O(h^{-1})h^5+O(1)h^2]=O(h^2). \tag{6}
\]

The output composition preserves these orders for the same reason as
above. The argument does not assume that any crossing falls on a grid
point, and it does not require differentiating the crossing time as
a separate event.

These are upper error bounds under explicit hypotheses, not exact
leading asymptotic constants or guaranteed ratios at every refinement.
Grazing contacts, infinitely many accumulating crossings, or a different
input-hold model require additional analysis before using (5)–(6).

## 5. Why individual refinement ratios need not be monotone

Near a transversal contact, a channel has a local quadratic positive-part
term: its value and first derivative agree at the seam, while the second
derivatives differ. Its state integration error depends on the fractional
position of the contact within the RK4 step and its half-time stages.

The differentiated field has a corresponding continuous piecewise-linear
term. Its quadrature error can have different magnitude or sign when the
grid is halved. The fractional contact position is doubled modulo one
at each refinement. Error coefficients can therefore oscillate even
while the error has an O(h²) envelope for sensitivities.

A tiny finite-difference mismatch verifies the implementation's
derivative of its own finite map. It does not by itself bound the
difference between that derivative and the continuous model's Jacobian.
This distinction is visible in the predeclared experiment below.

## 6. Predeclared contact experiment

PROTOCOL.json was written before execution and fixes both fixtures,
eight substep counts, two ODE tolerances, FD coordinates and checks.
The original moving/scalar source hashes are required; neither changed.

Both fixtures use T=0.8, initial compatible cost 0.4, v0=0 and target
cost K=0.57. The lower fixture starts at b0−0.03 with drive 1.6. The upper
fixture starts at H−0.03 with drive 2.0. N is 2,4,8,16,32,64,128,256.

The tighter DOP853 integration reports one required contact per fixture:

| Fixture | Crossing time | Crossing speed |
|---|---:|---:|
| Lower, x=b(t) | 0.035749072404627054 | 0.8381767955641549 |
| Upper, x=H | 0.05337328889393597 | 0.5599908114357661 |

A separate tolerance refinement gives value disagreements
\(3.069\times10^{-16}\) and \(3.768\times10^{-15}\), and Jacobian
disagreements \(3.557\times10^{-12}\) and \(3.270\times10^{-11}\).
These are numerical agreement diagnostics, not interval enclosures.
The reference uses the same qualified field derivatives, with a
different time integrator from RK4.

| Fixture | Value error, N=2 | Value error, N=256 | Jacobian error, N=2 | Jacobian error, N=256 |
|---|---:|---:|---:|---:|
| Lower | \(4.4942\times10^{-5}\) | \(7.4670\times10^{-11}\) | \(3.9895\times10^{-3}\) | \(4.7986\times10^{-7}\) |
| Upper | \(1.5891\times10^{-4}\) | \(4.2314\times10^{-11}\) | \(8.5847\times10^{-3}\) | \(5.4354\times10^{-7}\) |

These are Euclidean/Frobenius norms of the specified seven endpoint
outputs or their 7-by-5 Jacobian. All eight levels, contact fractions
and individual error ratios are retained in QUALIFICATION.json and NPZ.

The upper gradient error rises from \(9.9984\times10^{-4}\) at N=4
to \(1.6118\times10^{-3}\) at N=8, then falls on finer grids.
No monotone consecutive error or forced observed-order gate was used.
This unfavorable refinement pair was not removed.

At the two preselected fixed N values, 8 and 64, complete finite
differences of all five input coordinates agree with each discrete
7-output Jacobian. The maximum scaled error across both fixtures and
configurations is \(1.580\times10^{-10}\). In particular, upper N=8
has \(9.572\times10^{-11}\) FD mismatch while its continuous-reference
Jacobian error is \(1.612\times10^{-3}\). These statements measure
different things and are both true.

The experiment used 56 successful macro-step evaluations, 112 saved-step
pullbacks and 12539 continuous-reference RHS evaluations, with zero
real-data rows and parameter updates. Recorded wall time was 0.5203 s.

This evidence supports convergence on the two declared contact paths.
It does not turn the finite error ratios into universal constants or
establish trained-network performance.

## 7. Independent every-level event audit

RK4 endpoint/stage records do not define a unique continuous trajectory.
contact_events_audit.py explicitly constructs a C1 Hermite diagnostic
interpolation through retained substep endpoints. With endpoint positions
x0,x1 and original-field endpoint slopes f0,f1, it uses

\[
 X(s)=x_0+hf_0s+[3(x_1-x_0)-h(2f_0+f_1)]s^2
       +[2(x_0-x_1)+h(f_0+f_1)]s^3,\quad 0\le s\le1.
\]

The saved binary64 nodes and evaluated slopes are treated as exact
rational inputs. Fraction arithmetic forms the coefficients and computes
the exact minimum of the quadratic X_t on each closed subinterval,
checking endpoints and an interior vertex when applicable.

All 16 fixture/level combinations have strictly positive interpolated
xdot, exceeding 0.5271 for the lower fixture and 0.4404 for the upper.
The held target is below b0, so b(t) decreases. Thus both X−H and X−b(t)
strictly increase. Initial signs are rational comparisons; final signs
use rational comparisons and target≤b(T)≤b0. This proves one lower and
zero upper contacts for every lower-fixture interpolant, and zero lower
and one upper contacts for every upper-fixture interpolant, with no
unobserved extra roots between saved nodes.

The unique crossing locations and speeds are then evaluated at 90 digits.
At N=256 the lower/upper speeds are 0.8381767402 and 0.5599908693, versus
reference speeds 0.8381767956 and 0.5599908114. Event-time discrepancies
are \(1.832\times10^{-10}\) and \(1.873\times10^{-11}\).
All coarser data remain in EVENTS_AUDIT.json; no monotone timing-error
claim is imposed.

The exact rational positivity statement applies to this declared
polynomial interpolation of numerical data. Field evaluation supplying
the slopes remains binary64, and the event locations/speeds are not
outward interval enclosures. This is not an interval certificate for
the true continuous ODE.

The audit verifies all 80 input arrays, calls neither step nor pullback
(enforced by rejection sentinels), and makes 1036 endpoint-field
evaluations plus two target inversions in approximately 0.0357 seconds.
No original state endpoint, objective, gradient, fixture or qualification
record is changed.
