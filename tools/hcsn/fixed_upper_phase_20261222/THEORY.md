# Two-state smooth phase dynamics from fixed-H Call/Risk channels

## Scope and exact model

This directory introduces a **new deterministic dynamical system**. It borrows
the analytic fields in
[fixed_upper.py](../fixed_upper_cost_20261222/fixed_upper.py); it does not claim
that the financial model itself, or the
[probability renewal model](../fixed_upper_temporal_20261222/THEORY.md),
has these equations.

Fix physical endpoints \(b<R<H\) and a compatible positive cost \(K_H(b)\).
The scalar model has drift \(\mu\), diffusion coefficient \(D>0\), discount
\(r>0\), reward \(q>0\), and field-shaping delay \(\tau>0\). Define

\[
 c(x)=C_b(x)/C_b(H),\qquad p(x)=P_b(x),\qquad b\le x\le H. \tag{1}
\]

Here \(P_b\) is specifically the repository's smooth Risk field defined below.
The equity/default analogy does not establish a biophysical identity or a new
financial pricing theorem. Extend each channel by its endpoint value outside
\([b,H]\). The new dynamics are

\[
 \dot x=u-\kappa x-Ac(x)-Bp(x)-v,\qquad
 \dot v=\epsilon(x-\gamma v), \tag{2}
\]

where \(\kappa,\epsilon,\gamma>0\), \(A,B\ge0\), and \(u\) is finite. The state
is two-dimensional, \((x,v)\). The recovery variable \(v\) is an addition to
the model, not a financial state or refractory queue.

All autonomous bifurcation and periodic-orbit results below assume constant
\(u,B\). The field boundary \(b\) is fixed in this study. There is no moving
default boundary, hard-threshold state update, reset, interlayer communication,
or implemented reverse pass in this directory. Closed-form channels do not
give a closed-form nonlinear flow. This is a low-state candidate, not a
reduction proved equivalent to the previous 63-coordinate three-cell network.

## 1. Channels, derivatives, and endpoint regularity

Let \(L=H-b\), \(y=x-b\), and let \(\lambda_+>0>\lambda_-\) solve
\(D\lambda^2+\mu\lambda-r=0\). Use coefficient names distinct from the
neuronal weights:

\[
 z=e^{(\lambda_--\lambda_+)L},\quad
 a_C=\frac{(1-e^{\lambda_-L})e^{-\lambda_+L}}{1-z},\quad
 b_C=\frac{1-e^{-\lambda_+L}}{1-z}.
\]

Then

\[
 C_b(x)=\frac q r\left[y-a_C\frac{e^{\lambda_+y}-1}{\lambda_+}
                         -b_C\frac{e^{\lambda_-y}-1}{\lambda_-}\right], \tag{3}
\]

and the discounted hitting field is

\[
 h(x)=\frac{\lambda_+e^{\lambda_-y}-\lambda_-z e^{\lambda_+y}}
            {\lambda_+-\lambda_-z}. \tag{4}
\]

With \(\delta=e^{-r\tau}\), \(\eta=1-\delta\), define

\[
 M=\frac{\eta}{\eta+\delta[1-h(R)]^2},\qquad
 p(x)=M h(x)[2-h(x)]. \tag{5}
\]

Thus \(h(b)=1\), \(h'(H)=0\), \(0<h\le1\), and \(h'<0\) inside. The amplitude
has \(0<M<1\). The Risk field obeys \(0<p\le M\), \(p'<0\) inside, and
\(p'(b)=p'(H)=0\). The Call satisfies \(C_b(b)=0\) and
\(C_b'(b)=C_b'(H)=0\). Its third derivative is

\[
 C_b'''(x)=-\frac q r\left[\lambda_+^2 a_C e^{\lambda_+y}
                          +\lambda_-^2 b_C e^{\lambda_-y}\right]<0. \tag{6}
\]

Consequently \(C_b'\) is strictly concave with zero endpoint values, hence
positive inside; \(C_b(H)>0\) and \(0\le c\le1\). The Risk jets are

\[
 \begin{aligned}
 p'&=2M(1-h)h',\\
 p''&=2M[(1-h)h''-(h')^2],\\
 p'''&=2M[(1-h)h'''-3h'h''].
 \end{aligned} \tag{7}
\]

The endpoint constant extensions are globally \(C^1\), with bounded first
derivatives, and analytic inside. They are generally not \(C^2\) across the
joins. Higher-order Hopf calculations occur in a strictly interior open
neighborhood; they never differentiate through a join.

The implementation uses the existing cancellation-aware field evaluator.
The qualifier independently evaluates exponential formulas at 80 and 160
digits and differentiates their values through order three. It separately
uses the installed mpmath interval backend for formula signs. High precision
alone would not constitute an outward enclosure.

## 2. Global well-posedness and dissipation

The extended vector field is globally Lipschitz in \((x,v)\), so solutions
exist uniquely for all finite times. For a quantitative bound set

\[
 E(x,v)=(\epsilon x^2+v^2)/2,\qquad U=|u|+A+BM.
\]

The cross terms cancel, and Young's inequality yields

\[
 \begin{aligned}
 \dot E
 &=-\epsilon\kappa x^2-\epsilon\gamma v^2
       +\epsilon x[u-Ac(x)-Bp(x)]\\
 &\le-\frac{\epsilon\kappa}{2}x^2-\epsilon\gamma v^2
       +\frac{\epsilon U^2}{2\kappa}\\
 &\le-\lambda E+\frac{\epsilon U^2}{2\kappa},
 \qquad \lambda=\min(\kappa,2\epsilon\gamma)>0.
 \end{aligned} \tag{8}
\]

Thus

\[
 E(t)\le e^{-\lambda t}E(0)
 +\frac{\epsilon U^2}{2\kappa\lambda}(1-e^{-\lambda t}). \tag{9}
\]

Every ellipse with energy radius strictly above
\(\epsilon U^2/(2\kappa\lambda)\) is absorbing. A uniform bound on
\(|u(t)|\) gives the same estimate for a bounded time-dependent input, but
does not imply periodicity. Dissipation bounds the state; it is compatible
with sustained oscillation.

## 3. Hopf point and the parameter path

Put \(f_B(x)=-\kappa x-Ac(x)-Bp(x)\) and \(a=\epsilon\gamma\).
For an interior \(\xi\), the family

\[
 u(B)=(\kappa+1/\gamma)\xi+Ac(\xi)+Bp(\xi) \tag{10}
\]

holds the equilibrium at \((\xi,\xi/\gamma)\). Its Jacobian is

\[
 J=\begin{pmatrix}f_B'(\xi)&-1\\ \epsilon&-a\end{pmatrix},\quad
 \operatorname{tr}J=f_B'(\xi)-a,\quad
 \det J=\epsilon[1-\gamma f_B'(\xi)]. \tag{11}
\]

The trace vanishes at

\[
 B_c=\frac{a+\kappa+Ac'(\xi)}{-p'(\xi)}>0. \tag{12}
\]

The Hopf frequency is real and nonzero when

\[
 \omega^2=\epsilon-a^2>0
 \quad\Longleftrightarrow\quad \epsilon\gamma^2<1. \tag{13}
\]

For the fixed-equilibrium family (10), transversality is

\[
 \left.\frac{d\,\operatorname{Re}\lambda}{dB}\right|_{B_c}
 =-\frac{p'(\xi)}2>0. \tag{14}
\]

The accompanying input adjustment is part of this statement.

For comparison, hold \(u\) fixed and differentiate
\(u+f_B(\xi)-\xi/\gamma=0\). At Hopf,

\[
 \frac{d\xi}{dB}=\frac{p(\xi)}{a-1/\gamma},\qquad
 \frac{d\,\operatorname{Re}\lambda}{dB}
 =\frac12\left[-p'(\xi)+f_{B_c}''(\xi)
                         \frac{p(\xi)}{a-1/\gamma}\right]. \tag{15}
\]

This slope can be negative: at the retained \(\xi=-0.48\) point it is
approximately \(-0.96563\), although (14) is positive.

If \(B\) is fixed and input \(u\) varies instead,

\[
 \frac{d\xi}{du}=\frac1{1/\gamma-a},\qquad
 \frac{d\,\operatorname{Re}\lambda}{du}
 =\frac{f_{B_c}''(\xi)}{2(1/\gamma-a)}. \tag{16}
\]

The input-threshold direction depends on \(f''\). Here \(\xi=-0.2\) has
positive input transversality and negative cubic coefficient; \(\xi=0.2\)
has negative input transversality. The qualified periodic orbit uses (10),
not an input sweep with fixed \(B\).

## 4. Independent derivation of the cubic Hopf coefficient

All derivatives here are at \((\xi,B_c)\). Set

\[
 X=x-\xi,\quad Y=(v-\xi/\gamma-aX)/\omega,\quad
 N(X)=f(\xi+X)-f(\xi)-aX.
\]

Since \(f'(\xi)=a\), write
\(N(X)=\alpha_2 X^2+\alpha_3 X^3+O(X^4)\), where
\(\alpha_2=f''/2\), \(\alpha_3=f'''/6\). The exact transformed equations are

\[
 \dot X=-\omega Y+N(X),\qquad
 \dot Y=\omega X-(a/\omega)N(X). \tag{17}
\]

Let \(X=\rho\cos\theta,\ Y=\rho\sin\theta,\ \nu=a/\omega\), and define

\[
 \begin{aligned}
 A_\theta&=\cos^2\theta(\cos\theta-\nu\sin\theta),\\
 B_\theta&=\cos^3\theta(\cos\theta-\nu\sin\theta),\\
 C_\theta&=\cos^2\theta(\sin\theta+\nu\cos\theta).
 \end{aligned}
\]

Dividing the radial equation by the angular equation gives

\[
 \frac{d\rho}{d\theta}
 =\frac{\alpha_2}{\omega}A_\theta\rho^2+
 \left[\frac{\alpha_3}{\omega}B_\theta+
       \frac{\alpha_2^2}{\omega^2}A_\theta C_\theta\right]\rho^3
 +O(\rho^4). \tag{18}
\]

The full-period integrals are

\[
 \int A_\theta=0,\qquad
 \int B_\theta=3\pi/4,\qquad
 \int A_\theta C_\theta=\nu\pi/2.
\]

The cubic contribution from iterating the quadratic term is the square of
its full-period integral, hence zero. Therefore the section return map is

\[
 \Pi(\rho)=\rho+\frac{2\pi}{\omega}\ell\rho^3+O(\rho^4),\qquad
 \boxed{\ell=\frac1{16}
   \left[f'''+\frac{a}{\omega^2}(f'')^2\right]}. \tag{19}
\]

This convention uses the radius in (17) and original time. Alternative
first-Lyapunov-coefficient conventions may differ by a positive factor;
the sign agrees.

For (10), set \(\sigma=-p'(\xi)/2>0\). The radial normal form is

\[
 \dot\rho=\sigma(B-B_c)\rho+\ell\rho^3+
                 \text{higher-order terms}. \tag{20}
\]

If \(\ell<0\), Hopf is supercritical: a locally stable small cycle exists
on the \(B>B_c\) side, with leading radius
\(\sqrt{-\sigma(B-B_c)/\ell}\).
If \(\ell>0\), the local branch is unstable and lies on the \(B<B_c\) side.
Zero cubic coefficient requires a higher-order analysis.

Smooth pasting does not determine this sign. The squared-curvature term
is nonnegative; the Call contribution to \(f'''=-Ac'''-Bp'''\) is also
nonnegative. The Risk shape and operating point can change the result.
Both signs occur in the retained examples.

## 5. A global sufficient condition for persistent periodic behavior

The positive exponential decomposition \(h=h_-+h_+\) in (4) gives

\[
 -h'=-\lambda_-h_--\lambda_+h_+
       \le(-\lambda_-)h.
\]

Since \(0\le h\le1\),

\[
 0\le-p'(x)\le 2M(-\lambda_-)h(1-h)
       \le M(-\lambda_-)/2=:S_p. \tag{21}
\]

Outside the interval \(p'=0\). With \(c'\ge0\), the condition

\[
 BS_p<\kappa+1/\gamma \tag{22}
\]

makes \(u+f_B(x)-x/\gamma\) strictly decreasing on the real line. Its
limits at negative and positive infinity have opposite signs, since the
channels are bounded. There is exactly one equilibrium.

Now use (10), assume (13), and impose

\[
 B_c<B<(\kappa+1/\gamma)/S_p. \tag{23}
\]

The unique equilibrium has positive trace. Also (22) gives
\(f_B'(\xi)<1/\gamma\), so its determinant is positive. It is a hyperbolic
repeller. A positive definite local quadratic form has positive derivative
near this source; any nonstationary trajectory leaves a sufficiently small
neighborhood and cannot re-enter it.

By (9), every trajectory is bounded. Its nonempty compact omega-limit set
cannot contain the unique repeller. The planar Poincare--Bendixson theorem
therefore makes the omega-limit set of each non-equilibrium trajectory a
periodic orbit. The global statement needs a \(C^1\) vector field; the
local Hopf theorem uses analyticity near the interior equilibrium.

This does not establish uniqueness of the cycle, one common asymptotic
phase, or a uniform convergence rate. The sufficient global existence
argument can also hold at positive-cubic operating points; a global cycle
and the local subcritical branch need not coincide.

At the chosen \(\xi=0.2\), \(S_p\approx0.08487752\), so the sufficient upper
weight is \(12.95985\), above \(B_c\approx6.86633\). The numerical orbit at
\(B=B_c+0.02\) is inside this interval. Interval formula evaluations give
positive uniqueness margin, equilibrium trace, and determinant.

## 6. Reproducible examples and numerical evidence

The stored constants are

\[
 \mu=-0.5,\ D=0.03125,\ r=0.5,\ q=1,\ \tau=0.1,\quad
 H=1.75,\ R=0.2,\ b=-0.5,\quad
 A=1,\ \kappa=0.1,\ \epsilon=0.1,\ \gamma=1.
\]

They give \(a=0.1,\omega=0.3\). Software interprets the supplied parameters
as binary64 numbers; the high-precision and interval calculations start
from exactly those same values. Every location from the small exploratory
scan is retained in [QUALIFICATION.json](QUALIFICATION.json).

| \(\xi\) | \(B_c\) | Cubic \(\ell\) | \(d\operatorname{Re}\lambda/du\), fixed \(B\) |
|---:|---:|---:|---:|
| -0.48 | 34.46004946 | 4.709850069 | 5.39058708 |
| -0.40 | 9.74296561 | -0.213381593 | 0.91720715 |
| -0.20 | 6.25948509 | -0.143555101 | 0.11320619 |
| 0.00 | 6.24164969 | -0.080916969 | -0.08704069 |
| 0.20 | 6.86632925 | -0.040310759 | -0.19339800 |
| 0.50 | 8.46214870 | 0.001620297 | -0.29141913 |
| 1.00 | 12.80027153 | 0.045837980 | -0.38527174 |
| 1.50 | 19.97071786 | 0.069720111 | -0.43868097 |

The 60-digit interval evaluations resolve all eight cubic signs, together
with positive frequency squared and fixed-equilibrium transversality.
Binary64 channel jets differ from the independent formulas by at most
\(7.25\times10^{-17}\) on the recorded relative scale. Differentiating
values with mpmath agrees with analytic jets to
\(2.22\times10^{-80}\); the 80-to-160-digit formula change is at most
\(8.26\times10^{-80}\).

At a critical weight, the ODE return-map estimate

\[
 \ell_{\rm num}(\rho)=\frac{\omega}{2\pi}
                         \frac{\Pi(\rho)-\rho}{\rho^3}
\]

agrees in sign with (19). For \(\xi=0.2\), radii
\(0.01,0.005,0.0025\) give relative discrepancies
\(6.13\times10^{-4},3.14\times10^{-4},1.59\times10^{-4}\).
For the positive-cubic \(\xi=-0.48\) example, radii
\(0.002,0.001,0.0005\) give
\(2.17\times10^{-3},1.44\times10^{-3},8.09\times10^{-4}\).

For \(\xi=0.2\), \(B=6.886329247658149\), and
\(u=1.3167728875499651\) from (10), a bracketed return-map solve finds:

| Quantity | Observed value |
|---|---:|
| Section radius | 0.1418780737827024 |
| Leading normal-form radius | 0.14502865455121025 |
| Period in model-time units | 20.970054754406533 |
| Return-radius residual | \(-5.55\times10^{-17}\) |
| Integral of divergence | -0.03623051819377908 |
| Nontrivial Floquet multiplier | 0.964417951972889 |
| Sampled \(x\) range | [0.05496671, 0.34237198] |

For an exact planar periodic orbit, the nontrivial multiplier equals
\(\exp(\int_0^T\operatorname{div}F\,dt)\). Here it is evaluated on a computed
closed return: numerical stability evidence, not an interval-validated
periodic orbit. The sampled range is not an interval enclosure between
samples.

DOP853 uses relative tolerance \(3\times10^{-12}\), absolute tolerance
\(10^{-13}\), and maximum step \(2\pi/(100\omega)\). All 13 unique orbit-root
evaluations and six critical-return evaluations are retained, totaling
57,398 right-hand-side evaluations. The divergence accumulator is a
diagnostic third integration coordinate, not a third neuronal state.
The final orbit's 513 time, state, and channel samples are stored in
[QUALIFICATION.npz](QUALIFICATION.npz).

The section routine is qualified for these near-critical radii. It has
not been qualified for arbitrary large radii or remote parameter values;
in particular it does not independently verify a positive initial section
velocity in that larger domain.

The installed mpmath interval backend supplies interval formula evaluations;
its implementation is not formally verified here. Those checks do not
certify the floating-point ODE integration, event localization, or root solve.
The exact conditional theorems and numerical orbit have different status.

## 7. Consequences and remaining work

This establishes a two-state globally dissipative continuous system using
the analytic Call/Risk fields, an explicit Hopf condition, an independently
derived cubic coefficient, retained examples of both Hopf types, and
deterministic evidence of a stable periodic orbit. Equation (16) also
identifies a fixed-\(B\) input-driven supercritical candidate at \(\xi=-0.2\).

It supports a smooth phase-neuron research direction. It does not establish
a biological action-potential shape: small Hopf cycles are approximately
sinusoidal. The observed cycle stays far above \(b=-0.5\); it is not an
absorbing-boundary crossing. Section crossings measure phase and period;
they are not state-update rules.

The fixed field boundary and Hopf parameter threshold have different roles.
Boundary communication, learned or moving \(b\), pulse shape, excitability,
refractory interpretation, network stability, task-relevant training, and
comparison with Transformer/SNN baselines require separate work.
The field-shaping \(\tau\) is not an actual hold time in (2).

The \(C^1\) vector field admits the usual finite-time state variational
equation. That fact alone does not qualify a numerical integrator's reverse
pass, guarantee well-conditioned long-horizon gradients, or replace learning
by editing. This directory claims no discrete BP qualification or real-data
training.
