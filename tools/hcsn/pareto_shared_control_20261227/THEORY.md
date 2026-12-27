# Common descent of margin and Risk errors in the retained control subspace

This is a separate adaptive follow-up to the physically reachable target trial,
whose aggregate squared error decreased while its Risk error increased. Its
targets, earlier results and frozen dynamics remain unchanged. The new protocol
uses exactly the same numeric targets and initial parameters. There is no
post-outcome target selection, objective rescaling or parameter sweep.

## 1. Method attribution and scope

The two-objective minimum-norm gradient combination is an established MGDA
construction. We use the parameter-gradient form described by Ozan Sener and
Vladlen Koltun, **Multi-Task Learning as Multi-Objective Optimization**, NeurIPS
2018, [primary paper](https://proceedings.neurips.cc/paper/2018/file/432aca3a1e345e339f35a30c8f65edce-Paper.pdf).
Section 3.1 distinguishes Pareto stationarity from global Pareto optimality;
Section 3.2, equation (4) and Algorithm 1 give the two-gradient clipped analytic
coefficient. We apply that construction in the fixed retained parameter
coordinates. We do not use the paper's later representation-level upper-bound
approximation, and claim neither a new gradient method nor gradient-free training.

The implementation reuses the frozen moving-implicit trajectory derivatives in
`../forward_tangent_edit_20261227/tangent.py`. The following argument assumes that
the two finite-horizon losses are differentiable at the current parameters and
uses their exact derivatives. In particular, a trajectory must avoid a
nondifferentiable upper clipping point. The implementation reports the distance
of every linearized trajectory to that point and refuses an exactly coincident
computed point. These binary64 checks are not an interval proof about every
rounding error. Actual candidate acceptance is verified independently by a new
free rollout.

## 2. Retained affine coordinates and the two gradients

Let `theta=vec(Theta)` use row-major order for the six shared raw-control
parameters. The fixed retained design `K=(0,0,1)` preserves both intercepts.
Choose orthonormal columns of `Q` spanning `ker(K tensor I2)`. Allowed changes
are `Delta theta=Qz`, and the two objectives are

\[
 L_1(\theta)=\sum_{t=1}^{64}(m_t-m_t^*)^2,\qquad
 L_2(\theta)=\sum_{t=1}^{64}(P_t-P_t^*)^2.
\]

With `J_i` the full-trajectory output Jacobian of channel `i` and `r_i` its
residual vector, the reduced gradients are

\[
 g_i=Q^T\nabla_\theta L_i=2(J_iQ)^T r_i,\qquad i=1,2.
\]

The frozen forward sensitivity includes all time steps and the state recurrence;
these are not gradients of a teacher-forced one-step loss. No cell pullback/VJP
is used in this computation, but these are still derivatives and gradients.

## 3. Closed-form minimum-norm combination

Minimize the squared norm on the segment joining the two gradients:

\[
 g_*=a g_1+(1-a)g_2,\qquad
 a\in\arg\min_{s\in[0,1]}\|s g_1+(1-s)g_2\|^2.
\]

If `g1 != g2`, differentiating the quadratic gives

\[
 a=\operatorname{clip}_{[0,1]}
 \frac{\|g_2\|^2-g_1^Tg_2}{\|g_1-g_2\|^2}.
\]

If the gradients are equal, any coefficient gives the same vector; the
implementation chooses `1/2`. For numerical arithmetic, a single common positive
scale can be removed from both gradients while computing `a`, then restored to
`g*`. This leaves the exact formula unchanged. The channels are not normalized
separately, and the actual direction is not normalized or trust-region clipped.

Since `g*` is the projection of the origin onto the convex segment, its
first-order variational inequality is

\[
 (g_i-g_*)^Tg_*\ge0\quad(i=1,2).
\]

Consequently

\[
 g_i^T(-g_*)\le-\|g_*\|^2.
\]

The parameter direction is `d=-Q g*`, so

\[
 \nabla_\theta L_i^T d=-g_i^Tg_*\le-\|g_*\|^2.
\]

If `g* != 0`, this is a strict common first-order descent direction. The exact
retained linear action remains unchanged because `(K tensor I2)Q=0`.

If `g*=0`, zero belongs to the convex hull of the two reduced gradients. There
is no direction whose two first-order directional derivatives are both strictly
negative: their convex combination would then be negative, contradicting its
zero value. Conversely, a nonzero minimum-norm vector supplies such a direction.
This is the first-order Pareto stationarity condition **on the retained affine
subspace**. It is not a proof of local or global Pareto optimality, a global
non-dominated update property, or impossibility of improving one channel while
the other has zero first-order change.

For example, `g1=(1,0)` and `g2=(-1,0)` have `a=1/2` and `g*=0`. Their squared
gradients are nonzero, yet no direction strictly descends both to first order.
This pure algebra case is a fixed negative control. The implementation calls a
numerically zero combination `computed_zero_combination`; it does not infer an
exact global theorem from floating-point cancellation. A nonzero vector whose
squared norm underflows is rejected as unresolved instead.

## 4. Actual per-channel acceptance

The initial candidate step size is `alpha=1`. At most sixteen halvings are
allowed, yielding the fixed list `1,1/2,...,1/65536`. For each candidate the entire
sequence is freely replayed from the fixed initial state. For both channels we
require

\[
 L_i(\theta+\alpha d)\le
 L_i(\theta)+c\alpha\nabla L_i^Td,
 \qquad c=10^{-4},
\]

and also

\[
 L_i(\theta)-L_i(\theta+\alpha d)>
 \max(10^{-12},64\epsilon_{\rm mach}\max(1,L_i(\theta))).
\]

An accepted candidate therefore decreases each recorded actual channel, and
also their sum. If any test fails, that candidate does not update the parameters.
If the entire finite search fails, the routine returns the original parameters
and stops the main trial. There is no fallback to aggregate-only acceptance.

With exact differentiable objectives and a nonzero `g*`, sufficiently small
positive steps satisfy the ordinary Armijo inequalities. That local fact does
not guarantee acceptance in this implementation: the search has a finite
halving budget and requires an absolute, resolvable decrease in each channel.
Search failure is not a Pareto stationarity proof. Conversely, passing the
recorded gate proves the stated numerical decrease only for this candidate and
task; it is not a guarantee for every future input or parameter update.

The 16-step zero-input retained trajectory is independently replayed before and
after the main training. Fixed-input affine action preservation and this actual
trajectory measurement are reported separately. No persistent model store is
mutated by this stateless suggestion routine.

## 5. Fixed protocol, negative control and cost

The main trial starts from the same saved original six parameters and runs at
most eight updates. It uses the saved feasible target and the same two input
coordinates, identity head and fixed initial state. No new target generation,
teacher weights, initial fit or regularization sweep is performed. Every mixing
coefficient, directional slope, projected gradient, actual candidate loss,
accepted alpha and rejection is retained.

The second fixed negative control deliberately reverses only the observation
derivative during creation of one fresh full-trajectory Trace. Its actual
outputs and contents are bound by the original factory. The derivative function
is restored before the proposed update is evaluated. Thus the resulting wrong
linearization must face the same actual free-run two-channel gate. The Trace is
not manually modified and re-signed to bypass content validation. All its
linearization and candidate costs are counted. Unexpected acceptance is retained
as a qualification failure rather than repaired by choosing another example.

Work includes model setup, every forward/tangent step, all root evaluations
returned by successful steps, every candidate, retained replays, nullspace SVDs
and gradient combinations. Failed steps' hidden internal root counts are marked
unknown. An independent wrapper counts step/root and analytic channel calls,
and forbids cell pullback. Reusing saved target bytes adds no target-generation
or physical-witness replay cost to this new experiment; those costs remain in
the earlier frozen record.

Monotone improvements in two synthetic errors, if observed, do not establish
better aggregate convergence, runtime, generalization, real-task performance,
spiking quality or large-model competitiveness. No global Pareto/NDU optimum or
new solution to general deep-network credit assignment is claimed.
