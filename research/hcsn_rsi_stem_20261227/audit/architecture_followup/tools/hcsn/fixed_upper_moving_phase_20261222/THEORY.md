# Three-state phase dynamics with a relaxed moving boundary

## Exact model and roles of the two costs

Fix the physical upper wall H and all scalar-field parameters. For positive
compatible costs \(K\in[K_{\min}^{\rm box},K_{\max}^{\rm box}]\), let
\(\beta(K)\) be the existing fixed-H compatible-cost inverse. Since
\(K_H'(b)<0\), its image is the interval

\[
 {\cal B}=[\beta(K_{\max}^{\rm box}),\beta(K_{\min}^{\rm box})]\subset(-\infty,R).
\]

Assume \(A,B\ge0\) and \(\kappa,\epsilon,\gamma,\lambda_b>0\). The scalar
model has positive diffusion, discount, reward and field delay, with
\(R<H\). The new state is \(Z=(x,v,b)\), with held controls (u,K)
on each macro step:

\[
 \begin{aligned}
 \dot x&=u-\kappa x-Ac(x;b)-Bp(x;b)-v,\\
 \dot v&=\epsilon(x-\gamma v),\\
 \dot b&=\lambda_b[\beta(K)-b].
 \end{aligned} \tag{1}
\]

The channels are the normalized Call and smooth Risk fields from
[the scalar model](../fixed_upper_cost_20261222/fixed_upper.py), with
the constant endpoint extension from
[the phase model](../fixed_upper_phase_20261222/THEORY.md).

The target \(\beta(K)\) is the scalar compatible policy boundary. Away from
equilibrium the relaxed actual b is different. Channels evaluated at actual
b correspond to the compatible cost \(K_H(b)\), generally not the held
target control K. Thus this is a newly defined phase/control system; it
is not a claim that an instantaneous optimal stopping condition for held K
continues to hold at every lagged b.

This model has three state coordinates per cell. It has no probability
density, absorbing-flux reset, or refractory queue. The field-shaping delay
is still a channel parameter, not an actual hold time in (1).

## 1. Exact boundary flow and invariant interval

Within a macro interval, write

\[
 q(t)=e^{-\lambda_b t},\qquad \alpha(t)=1-q(t),\qquad b_*=\beta(K).
\]

Then

\[
 b(t)=q(t)b_0+\alpha(t)b_* . \tag{2}
\]

If \(b_0\in{\cal B}\) and K is in its cost box, every intermediate boundary
and endpoint remains in \({\cal B}\). This holds across arbitrary prescribed
control switches between macro intervals; state itself remains continuous.

The reference computes \(\beta(K)\) once per macro step. It uses
b0+alpha*(target-b0), with expm1 for alpha, at every RK4 stage.
All stage times are measured from the original macro-step boundary b0,
including stages in later substeps. The final b is also evaluated from (2).
No numerical ODE integrator is used for b.

This is a true time-varying boundary in the phase vector field.
Freezing b for a full step or replacing it immediately by beta(K) would be
different models. There is no finite-volume mesh remapping here.

## 2. Joint C1 regularity and shape derivatives

Use \(k_a=K_H(b)\). At fixed physical x and fixed H, the shape chain is

\[
 \partial_b c(x;b)
   =\partial_K c(x;k_a)\,K_H'(b),\qquad
 \partial_b p(x;b)
   =\partial_K p(x;k_a)\,K_H'(b).
 \tag{3}
\]

The cost partials on the right are the scalar model's derivatives at its
current actual-boundary field. The target derivative \(\beta'(K)\) plays
a separate role only in (2). Applying the target K inside (3) would
differentiate the wrong channel family.

In particular, the normalization \(C_b(H)\) changes with b and must be
included. The existing normalized_call_cost_derivative includes it.

At \(x=b\), both spatial channel derivatives vanish. The lower continuation
has \(c=0\) and \(p=M(b)\), so its shape derivatives are 0 and \(M'(b)\).
These match the interior limits. At fixed H, the upper continuation has
\(c=1,p=p(H;b)\), with shape derivatives 0 and \(\partial_b p(H;b)\).
Spatial derivatives vanish there as well.

Therefore the extension is jointly C1 in (x,b) on the admissible strip,
even though it is generally not C2 at the joins. There is no derivative
of a hard state-reset step to replace with a surrogate.

## 3. Well-posedness, boundedness, and finite-time sensitivity

The b box is compact and lies strictly below R. Normalization \(C_b(H)\)
is positive throughout it, and its minimum is positive. Analytic field
coefficients and their first shape derivatives are continuous there.

Inside \(x\in[\min{\cal B},H]\), boundedness of the first (x,b) derivatives
follows from joint continuity on a compact set. Outside that interval,
spatial derivatives vanish and shape derivatives are endpoint derivatives
on the same b box. Thus all first channel derivatives are uniformly bounded.
The complete state vector field is globally Lipschitz on the admissible
strip, with linear growth in (x,v), for bounded prescribed controls.

Let \(\bar M=\max_{b\in{\cal B}}M(b)\le1\),
\(U=\sup_t|u(t)|+A+B\bar M\), and
\(E=(\epsilon x^2+v^2)/2\). The cross terms cancel exactly:

\[
 \dot E\le-\lambda_E E+\frac{\epsilon U^2}{2\kappa},
 \qquad \lambda_E=\min(\kappa,2\epsilon\gamma)>0. \tag{5}
\]

No boundary-velocity term enters because E depends only on x and v.
Hence an absorbing ellipse times the b box bounds the continuous state.
This remains true for bounded prescribed time-dependent controls.

The Jacobians of the held-control finite-time flow exist and obey the
usual variational equations. A uniform Jacobian norm bound L on this
admissible strip gives a finite-horizon bound proportional to exp(LT).
This is a finite-time differentiability statement, not a claim of
long-horizon contraction or uniformly well-conditioned learning.

## 4. Hopf structure under constant external controls

For constant K, the plane \(b=b_*=\beta(K)\) is exactly invariant.
At an equilibrium \(x=\xi,v=\xi/\gamma,b=b_*\), define
\(f(x;b)=-\kappa x-Ac(x;b)-Bp(x;b)\) and \(a=\epsilon\gamma\). The
continuous Jacobian is

\[
 J_3=
 \begin{pmatrix}
 f_x&-1&f_b\\
 \epsilon&-a&0\\
 0&0&-\lambda_b
 \end{pmatrix}. \tag{6}
\]

Its spectrum is the two-state spectrum together with \(-\lambda_b\).
At a two-state Hopf point, the invariant plane is tangent to the center
eigenspace and is an exact center manifold. Its restricted vector field
is exactly the original two-state phase system at b*. Therefore the
same canonical-radius cubic coefficient applies:

\[
 \ell=\frac1{16}
 \left[f_{xxx}+\frac{a}{\omega^2}(f_{xx})^2\right],
 \quad \omega^2=\epsilon-a^2>0. \tag{7}
\]

This is stronger than a spectral analogy: the entire restricted nonlinear
dynamics agree. The shape term f_b affects transients and gradients off
the plane; it is not being discarded from the model.

Likewise, a periodic orbit in that plane remains a periodic orbit of
the three-state system. Its monodromy matrix is block triangular, with
the planar multipliers and the extra multiplier
\(\exp(-\lambda_b T)\). A locally orbitally stable planar cycle therefore
remains locally orbitally stable in the boundary direction.

These conclusions hold for constant external/held controls with the
specified family of parameter variation. If K is instantaneously fed
back from this cell's own x/v, the bottom row gains coupling terms and
the triangular argument no longer applies. Varying K as a bifurcation
parameter also moves the equilibrium boundary and needs its own full
transversality calculation.

## 5. Margin carries phase; boundary alone has a different role

For constant K, b converges monotonically to b*. Once on the invariant
plane, b is constant even when x and v oscillate. An independently
controlled b signal alone therefore does not convey the oscillator's
phase. The continuous margin \(x-b\) does.

The reference exposes outputs

\[
 O=(c(x;b),p(x;b),x-b,b).
\]

Their Jacobian with respect to (x,v,b) is

\[
 O_Z=
 \begin{pmatrix}
 c_x&0&c_b\\
 p_x&0&p_b\\
 1&0&-1\\
 0&0&1
 \end{pmatrix}. \tag{8}
\]

A later layer may use the margin as its continuous message. This does
not insert a hard threshold or claim that a margin crossing causes an
absorbing reset. The boundary and margin are available as distinct
quantities with distinct interpretations.


## 6. Exact-boundary RK4 and its full discrete pullback

The endpoint of (2) is exact. The x/v flow is approximated with M ordinary
RK4 substeps of width \(h=\Delta/M\). During substep n, each stage uses
its absolute macro time \(t_{nj}=(n+c_j)h\), where
\(c_j=(0,1/2,1/2,1)\). In particular, repeated half-time stages have the
same b but generally different x/v stage states.

Let \(w=(x,v)\), \(k_j=F(w_j,b(t_j),u)\). The usual RK4 update is

\[
 w_+=w_0+h(k_1+2k_2+2k_3+k_4)/6.
\]

Its reverse differentiates each stage evaluation and each affine
stage-state construction. With \(f_b=-Ac_b-Bp_b\),

\[
 F_w=\begin{pmatrix}
 -\kappa-Ac_x-Bp_x&-1\\
 \epsilon&-\epsilon\gamma
 \end{pmatrix},\qquad
 F_b=(f_b,0)^\top,\qquad F_u=(1,0)^\top .
 \tag{9}
\]

First add \(O_Z^\top\bar O\) to the endpoint state cotangent. If
\(\bar k_{j,x}\) denotes the first component of each reverse RK4 stage
RHS cotangent, including all step-size weights and downstream chains,
the boundary/control contributions are

\[
 \begin{aligned}
 \bar b_0&=q(\Delta)\bar b_+
       +\sum_j q(t_j)f_{b,j}\bar k_{j,x},\\
 \bar b_*&=\alpha(\Delta)\bar b_+
       +\sum_j\alpha(t_j)f_{b,j}\bar k_{j,x},\\
 \bar u&=\sum_j\bar k_{j,x},\qquad
 \bar K=\beta'(K)\bar b_* .
 \end{aligned} \tag{10}
\]

The sums include all stages in all substeps. Here the endpoint b cotangent
means its value before adding the stage contributions. The x/v reverse
passes through every RK4 stage and substep; no state or stage is detached.
For a sequence, the full three-dimensional old-state cotangent becomes
the preceding step's terminal cotangent.

The two derivative chains are deliberately different:
\(K_H'(b_j)\) shapes the channel at the actual stage boundary, while
\(\beta'(K)\) maps the held target control to the target boundary.
There is exactly one target-cost inversion per macro step, including
when any number of pullbacks are requested from its saved trace.

This is the exact derivative of the specified finite numerical map, up
to floating-point arithmetic. It is not an exact time-domain solution
for x/v and is not an unqualified continuous-adjoint formula. Immutable
saved arrays and a full configuration signature bind a pullback to its
own operator.

At a constant-control equilibrium on the invariant plane, the finite
map's state Jacobian is block triangular. Its planar block is
\(R_4(hJ_2)^M\), and its boundary multiplier is
\(e^{-\lambda_b\Delta}\), where
\(R_4(z)=1+z+z^2/2+z^3/6+z^4/24\).
At a continuous Hopf point,

\[
 |R_4(i h\omega)|^2
  =1-(h\omega)^6/72+(h\omega)^8/576. \tag{11}
\]

For \(0<h\omega<\sqrt8\), this introduces a small numerical damping.
The continuous Hopf parameter and the exact finite-RK4 bifurcation
parameter must therefore not be identified.

## 7. A conditional global bound for the discrete reference

Continuous dissipativity does not by itself make arbitrary explicit
steps stable. A direct discrete bound is available for the actual
RK4 algorithm under a checkable linear-step condition.

Write \(F(w,b,u)=A_0w+e_1g(w,b,u)\), with

\[
 A_0=\begin{pmatrix}-\kappa&-1\\\epsilon&-\epsilon\gamma\end{pmatrix},
 \qquad g=u-Ac-Bp,\qquad |g|\le U_{\max}+A+B\bar M .
\]

Expanding the four stages, without differentiating or approximating
their nonlinear g values, gives the exact algebraic identity

\[
 w_+=G w+\sum_{j=1}^4 Q_je_1g_j,\qquad G=R_4(hA_0), \tag{12}
\]

where

\[
 \begin{aligned}
 Q_1&=\tfrac h6(I+hA_0+\tfrac{h^2}2A_0^2+\tfrac{h^3}4A_0^3),\\
 Q_2&=\tfrac h6(2I+hA_0+\tfrac{h^2}2A_0^2),\\
 Q_3&=\tfrac h6(2I+hA_0),\qquad Q_4=\tfrac h6I .
 \end{aligned}
\]

If \(\rho(G)<1\), solve the discrete Lyapunov equation
\(G^\top P G-P=-I\), which has \(P\succ0\). Then
\(q_P=\|G\|_P<1\), and

\[
 \|w_+\|_P\le q_P\|w\|_P+
 (U_{\max}+A+B\bar M)\sum_j\|Q_je_1\|_P. \tag{13}
\]

Iteration gives a global asymptotic bound equal to the second term
divided by \(1-q_P\). Stage boundaries remain in the same compact box
by (2), so this is a bound for the full three-state discrete system.

For the qualified default \(\kappa=\epsilon\gamma=0.1\),
\(P=\operatorname{diag}(\epsilon,1)\) makes the similarity-transformed
linear part a damped rotation. Thus

\[
 q_P=|R_4(h[-\kappa+i\sqrt{\epsilon}])|.
\]

The frequency \(\sqrt{\epsilon}\) here belongs to the damped linear
decomposition \(A_0\); it is not the Hopf frequency in (7).
With h=0.05, q is approximately 0.9950124792031101.
Using \(|u|\le2\) and the conservative \(\bar M\le1\) gives weighted
asymptotic radius 29.28106288130213. This deliberately loose bound is
a boundedness certificate, not a prediction of cycle amplitude.

A finite feedforward sample-and-hold cascade also admits a bound by
induction if each layer's K stays in its box, each linear RK4 part
meets its condition, and each u is an affine function of bounded
lower-layer margins with finite weights. This statement does not cover
unbounded instantaneous self-feedback in u or K. It is not a
trajectory-difference contraction result and does not apply to
arbitrarily large explicit step sizes.

## 8. Deterministic qualification and its limits

The saved [qualification report](QUALIFICATION.json) binds source hashes,
environment, configuration and 42 numerical arrays in
[QUALIFICATION.npz](QUALIFICATION.npz). It records no data fitting and
no parameter updates.

| Check | Recorded result |
|---|---:|
| Seven endpoint/state/channel outputs versus five old-state/control inputs | maximum scaled FD error \(2.403\times10^{-11}\) |
| Twelve steps, all 27 initial-state/control coordinates | maximum scaled FD error \(1.566\times10^{-11}\) |
| Actual-boundary versus incorrectly substituted target-boundary fields | difference 0.0850312 in the selected example |
| Twenty alternating endpoint controls | maximum exact-boundary recurrence error \(1.111\times10^{-16}\) |
| Continuous equilibrium spectrum | \(-2,\ \pm0.3i\), up to roundoff |
| Planar cubic at the inherited Hopf point | \(-0.14355510057537624\) |
| Finite-map planar Jacobian versus RK4 stability polynomial | error \(7.355\times10^{-17}\) |

The same physical macro interval T=0.8 was integrated with 1, 2, 4, 8,
16 and 32 substeps. An independent DOP853 integration solves both the
two-state ODE and its five-input variational equation while using exact
b(t). Its relative/absolute tolerances are \(3\times10^{-13}\) and
\(10^{-14}\), with 1937 RHS evaluations.

Across these fixed inputs, state/output error falls from
\(2.6154\times10^{-3}\) to \(5.0952\times10^{-9}\), and full-Jacobian
error falls from \(2.8869\times10^{-2}\) to \(6.9514\times10^{-8}\).
The final successive error ratios are 15.87 and 15.81. All recorded
RK stages stay strictly inside the smooth channel region in this
refinement study. This is numerical consistency on a specified path;
it is not a global convergence theorem through C1 contacts.

### The initial C1 difference check and its correction

The first qualifier run failed a raw central-difference gate at the
upper constant-extension contact. Its exact source is retained as
[qualify_attempt_1.py.txt](qualify_attempt_1.py.txt), and
[ATTEMPTS.json](ATTEMPTS.json) records the failed job and diagnostic
matrices. No model, physical parameter, starting state, control,
time mesh or finite-difference width was changed.

At \(x=H\), the normalized Call has \(c_x=0\), generally nonzero
left second derivative, and zero right second derivative. Therefore

\[
 \frac{c(H+h)-c(H-h)}{2h}
 =-\tfrac14 c_{xx}(H^-)h+O(h^2). \tag{14}
\]

The expected error is first order. At h=\(2\times10^{-6}\), the
predicted leading raw value was \(5.7883414\times10^{-6}\), while the
observed raw value was approximately \(5.7882865\times10^{-6}\).
It exceeded the original \(5\times10^{-6}\) gate.

The corrected qualifier keeps every raw central result and also checks
the analytic first derivative with both left and right three-point
one-sided formulas at each C1 join. Their maximum scaled errors are
\(4.118\times10^{-11}\) at the lower join and
\(2.776\times10^{-10}\) at the upper join. Interior and extension
central checks remain around \(10^{-11}\). This verifies the stated C1
contract without pretending that the extension is globally C2.

The successful qualification used 698 macro steps, one target inverse
per successful step, and 68 successful saved-step pullbacks. Reported
execution time was approximately 0.2504 seconds on the recorded ROG
environment. This is a small correctness experiment, not a training
speed benchmark.

## 9. What this bridge does and does not establish

The exact boundary relaxation, smooth two-state phase dynamics, actual
boundary shape derivatives, and their full discrete reverse now coexist
in one three-state reference. At constant external controls the previous
Hopf structure survives by an exact invariant-plane argument.

This does not turn the scalar financial-inspired field construction into
the original financial dynamics, a probability renewal model, or a
biological neuron model. A small Hopf cycle need not cross b or resemble
a sharp biological spike. The scalar delay parameter does not add a
dynamical refractory period to this phase model.

The x/v dynamics do not acquire an analytic time-domain solution merely
because their channel fields have analytic formulas. Only b is evolved
in closed form here. A later network must define its own message timing,
control parameterization and loss before network-level BP or stability
claims can be evaluated.

The known-next-state, fixed-boundary implicit edit theorem in
[the separate edit package](../fixed_upper_phase_edit_20261222/THEORY.md)
does not automatically apply to this moving-boundary RK4 map. It has a
different numerical rule and state/control dependence. Neither result
supplies task-useful internal target states or solves temporal credit
assignment from labels.

No multimodal representation, large-model scaling result, comparison
against SNNs/Transformers, or training-time advantage is claimed by this
deterministic bridge.
