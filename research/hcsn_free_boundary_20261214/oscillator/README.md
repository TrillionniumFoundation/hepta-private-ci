# Autonomous continuous dual-channel oscillator

## Result and interpretation

For the **new isolated fixed-centre approximate field with gain g=1.8**, a
strict trapping rectangle, a unique hyperbolic repelling equilibrium, and
Poincare–Bendixson establish at least one nonconstant periodic orbit. That orbit
crosses the chosen margin section `x=d=.05` transversely in both directions.
The state evolution contains no binary step or reset. The guard is a fixed C1
force, not an event-dependent intervention.

This variant does not overwrite the existing gain 1.62 models. Gain1.62 has a
locally stable equilibrium at the fixed centre, which **does not exclude other
cycles**. The frozen numerical comparison in fact observed repeated finite
excursions for both gains. The new gain supplies a repeller-based existence
argument; it is not evidence that the old gain could never oscillate.

The selected gain 1.8 run had only three upward section crossings by T=400. The
five-crossing diagnostic is **false**, and the last-three-period diagnostic is
null. These observations are retained without extending the horizon. The
mathematical existence proof is separate from finite numerical recurrence.
Cycle uniqueness, a globally unique attractor, and stability rates are not
proved.

## Precisely specified approximate field

Liquidity amplitude is zero. At normalized liquidity zero the seven
Chebyshev values are `[1,0,-1,0,1,0,-1]`. `build_cache.py` forms the coefficient
sums with exact fractions and rounds each once to binary64. The largest
coefficient rounding error is approximately `2.0348e-16`.

The theorem treats the **saved rounded cache coefficients as exact real
constants**. Their sign properties are checked independently, so strict
inequalities are not silently transferred across coefficient rounding. This
field is an approximation; no uniform error relative to the full financial
closed forms is certified here.

For x>0, with s=.3,

\[
 A(x)=x^2P(x/s),\qquad
 R(x)=1-\rho-\rho x+x^2Q(x/s).
\]

For x<=0, `A(x)=0` and `R(x)=1-rho*exp(x)`. Values and first derivatives
match at zero. `proof.py` checks the positive-side polynomials using exact
Bernstein coefficients on `[0,U]`:

| Exact bound, approximately displayed | Value |
|---|---:|
| rho | 0.88576199663835 |
| Minimum Bernstein coefficient of P(x/s) | 2.4514434506752893 |
| Minimum Bernstein coefficient of R | 0.006766786566490078 |
| Maximum Bernstein coefficient of R | 0.11423800336165002 |

The Bernstein convex-hull property gives A>=0 and 0<R<1 on the positive
interval. The negative branch has 0<R<1 because 0<rho<1 and x<=0. This
independently supplies the field bounds used below. It is not a binary64
trajectory enclosure.

## Model and channel roles

Set `L=-1`, `U=.3`, `m=.05`, `d=.05`, `epsilon=.03`, and guard strength
`Kg=8`. Define

\[
 q(x)={(x-L)(U-x)\over-LU},\qquad
 \kappa(x)=1+{A(x)\over4(1+A(x))}.
\]

Let S(t) be zero for t<=0, `3*t*t-2*t*t*t` for 0<t<1, and one for t>=1.
The inward force is

\[
 u_g(x)=K_g\left[S\left({L+2m-x\over m}\right)
 -S\left({x-(U-2m)\over m}\right)\right].
\]

The autonomous two-dimensional system is

\[
 \dot x=q(x)[-\kappa(x)(x-d)-gR(x)+h+u_g(x)],\qquad
 \dot h=q(x)\epsilon[gR(x)-h].
\]

The call-like channel increases a restoring coefficient between 1 and 1.25.
The decreasing risk channel has regenerative slope: the derivative of
`-g R(x)` is positive where R'(x)<0. Recovery h relaxes toward gR on a slower
epsilon scale, opposing a negative excursion after risk has accumulated and
relaxing during a positive excursion. These force/recovery couplings are
neural design choices; financial valuation does not prescribe this ODE.

The guard is added before q, is identically zero on `[L+2m,U-2m]`, and has C1
joins. It is not C2. States are not clipped. Gain and epsilon remain constant
within each forward trajectory.

## Real-arithmetic proof

### Trapping rectangle

Consider `Dg=[L+m,U-m] x [0,g]`. On the outer x interval and 0<=h<=g,

\[
 | -\kappa(x)(x-d)-gR(x)+h|
 \le {5\over4}\max(|L-d|,|U-d|)+2g.
\]

For g=1.8 this conservative bound is about 4.9125, strictly below 8. The
guard is +8 at the left margin face and -8 at the right face; both therefore
point strictly inward. At h=0, hdot is positive. At h=g, hdot is negative
because 0<R<1. Corners satisfy both inward conditions. The rectangle is
positively invariant, and local C1 regularity on its neighborhood ensures
forward continuation. On it,

\[
 q(x)\ge {m(U-L-m)\over-LU}
 =0.20833333333333334\ldots>0.
\]

All constants in `proof.json` are exact fractions of the stored binary64
numbers. Approximate decimal displays are not substituted into the proof.

### Unique equilibrium and linear sign threshold

An equilibrium must satisfy h=gR(x). The remaining equation is
`-kappa(x)*(x-d)+ug(x)=0`. For x<d its first term is strictly positive and the
guard is nonnegative; for x>d both signs reverse. Thus the unique equilibrium
is `(d,g R(d))`, strictly inside the rectangle. The guard vanishes near it.

At equilibrium the whole field vanishes, so differentiating q contributes no
extra term:

\[
 J_*=q(d)\begin{pmatrix}
 -\kappa(d)-gR'(d)&1\\
 \epsilon gR'(d)&-\epsilon
 \end{pmatrix}.
\]

Consequently,

\[
 \operatorname{tr}J_*=q(d)[-\kappa(d)-gR'(d)-\epsilon],\qquad
 \det J_*=q(d)^2\epsilon\kappa(d)>0.
\]

The exact linear trace threshold is

\[
 g_{\rm crit}={\kappa(d)+\epsilon\over-R'(d)}
 =1.6313512309042586\ldots.
\]

| Quantity | Approximate cached-field value |
|---|---:|
| A(d) | 0.008305925897376882 |
| R(d) | 0.0765521502060606 |
| R'(d) | -0.6326408175596352 |
| kappa(d) | 1.0020593764461874 |
| q(d) | 0.875 |

| Gain | Trace before q | Trace of J | Determinant | Discriminant | Local type |
|---|---:|---:|---:|---:|---|
| 1.62 | -0.00718125199957833 | -0.006283595499631039 | 0.023016051302748364 | -0.09202472163859048 | Stable focus |
| 1.8 | 0.10669409516115597 | 0.09335733326601146 | 0.023016051302748364 | -0.08334861353645233 | Unstable focus |

Gain1.8 was prescribed from this threshold before trajectories; there was no
gain sweep or retrospective selection. Positive trace and determinant imply
a hyperbolic repeller. A trace sign change alone is not a nondegenerate Hopf
proof: no first Lyapunov coefficient is supplied.

### Existence of a nonconstant periodic orbit

A non-equilibrium trajectory trapped in the compact rectangle has a nonempty
compact omega-limit set. The unique equilibrium is a hyperbolic repeller and
is stable in reversed time. It cannot be an omega-limit point of a
nonconstant forward trajectory. Equivalently, a small repelling Lyapunov
neighborhood can be removed to create a trapping annulus without equilibria.
Poincare–Bendixson then makes the omega-limit set a nonconstant periodic orbit.

The classical ingredients are in Simon Brendle's Stanford
[Ordinary Differential Equations notes](https://web.stanford.edu/class/math63cm/ode.pdf):
Proposition 5.9 excludes backward-stable equilibria from a nonconstant forward
orbit's omega-limit set; the theorem in section 5.3 handles a nonempty compact
omega-limit set without equilibria. The rectangle, equilibrium algebra, and
exact signs above are the model-specific contribution. This Python program
checks those inequalities, not a formalized proof of the topological theorem.

No unique-cycle assertion is required. Different initial states could
approach different periodic orbits; no stability multiplier or convergence
rate is proved.

### Recurrent transverse margin crossings

Adding the first equation to the second divided by epsilon gives

\[
 {d\over dt}(x+h/\epsilon)
 =q(x)[-\kappa(x)(x-d)+u_g(x)].
\]

The right side is positive for x<d and negative for x>d. Its integral over a
full period is zero, so a nonconstant periodic orbit cannot stay entirely on
either side of d. At x=d, `xdot=q(d)*(h-h*)`; zero velocity there would imply
the equilibrium and is excluded on a nonconstant orbit. Crossings are thus
transverse and recurrent along the periodic orbit.

This concerns the chosen section d=.05. No analytic amplitude bound forcing
every cycle to cross the financial contact x=0 is proved. The retained
numerical excursions cross zero, but that observation is not inserted into
the existence proof.

## Frozen finite experiment

Both gains start at `[x,h]=[.018,0]`, epsilon=.03, and run to fixed T=400.
DOP853 uses rtol 1e-10, atol 1e-12, max_step .05, and a hard budget of 150,000 RHS
calls per run. Samples are retained every .1 unit; all detected x=.05 roots,
directions, states, and crossing velocities are retained.

Final model SHA-256:
`5f995685cdf371fdf3f8e420e95a31bf7bc1d0c2a21b39b4b114cbb5d13ecdcb`.
Final protocol SHA-256:
`ca4a99dcb30590fe3146712176791389f3aa37ca4c836df9fde2f67d4f70f22f`.

Before any trajectory, a unit assertion found an 8.67e-19 discrepancy between
two multiplication orders in the derivative routine's returned field. Only
that operation order was aligned. The original frozen protocol, source,
proof, and failed observation remain in `history/initial_unit_failure/`.
The revised protocol was frozen before rerun. No tolerance, gain, solver, or
initial condition changed. All five tests then passed.

| Finite observation | g=1.62 | g=1.8 |
|---|---:|---:|
| Minimum sampled x | -0.7731551505 | -0.9032900788 |
| Maximum sampled x | 0.2034015583 | 0.2046276565 |
| Minimum sampled q | 0.3874890509 | 0.3829605420 |
| Guard-active fraction | 0.1157211 | 0.5343664 |
| Upward section crossings | 5 | 3 |
| At least five upward crossings | true | **false** |
| Last complete observed return interval | 77.76192705 | 130.48930400 |
| Last complete sampled cycle amplitude | 0.26857132 | 0.84084095 |
| RHS calls | 108,713 | 109,313 |
| CPU integration wall time | 2.582s | 2.665s |

![Both gains retained margin traces and phase portraits](diagnostics.png)

For g=1.8, upward times were
`[27.0859366979,161.7295331822,292.2188371799]`, with return intervals
`[134.6435964842,130.4893039977]`. The second and third return h values differ
by about 3.42e-13. These are finite observations, not proofs of exact numerical
periodicity, uniqueness, orbital stability, or a converged period. Two
complete intervals cannot supply the frozen last-three-period diagnostic;
its stored value is null.

For g=1.62, the last complete intervals were approximately
`77.79329157,77.76223283,77.76192705`. Return h differences also decreased and
the full sampled amplitude remained near .26857. This is consistent with a
cycle outside the local stable-equilibrium basin. Basin geometry and
coexistence are not certified. The observation rules out describing the
negative local trace as a global no-oscillation result.

The tail window `[300,400]` is shorter than the selected return interval. Its
amplitude .13671 omits part of a cycle and must not be presented as the full
selected-cycle amplitude. Complete-cycle samples and raw traces are retained.

## Finite BP and a possible outgoing message

The vector field is C1 in the state and constant gain/epsilon parameters.
Finite-time sensitivities satisfy `Sdot=F_state*S+F_parameter`; the classical
flow differentiability theorem is stated in section 3.5 of Brendle's notes.
This gives no useful lower bound on long-horizon gradient size or condition
number.

Analytic Jacobians are exposed with parameter columns `[gain,epsilon]`.
A finite reverse-mode check differentiates 400 RK4 steps over T=2 and a fixed
quadratic terminal readout. It checks initial x, initial h, gain, and epsilon
against whole-trajectory complex-step and central finite differences. This
is a backward chain through the discrete solver, not a trained-task benchmark.

| Finite BP diagnostic | g=1.62 | g=1.8 |
|---|---:|---:|
| Max gradient error vs complex-step | 2.00e-15 | 3.55e-15 |
| Max gradient error vs central differences | 3.06e-10 | 3.56e-9 |
| State error vs DOP853 | 3.61e-12 | 1.18e-10 |

At zero liquidity amplitude, boundary b is constant, so a boundary-only
outgoing value carries no varying pulse information. The log margin `x=log(V/Vb)`,
or a continuous channel function, varies and can serve as a future output.
Coupling it to another cell changes that field; this isolated proof establishes
neither synchronization nor periodicity of a coupled network. Event-time
derivatives need their own transverse-crossing conditioning checks.

## Costs, artifacts, and reproduction

The full finite validation took about 6.01 seconds on a local CPU. The static
cache avoids repeated liquidity preparation, but no matched training task,
GPU experiment, energy measurement, or hardware advantage was measured.

`model.py`, `build_cache.py`, and `centre_coefficients.json` define the variant.
`proof.py`/`proof.json` provide exact inequalities; `protocol.json` freezes the
plan; `validate.py`/`RESULTS.json` and `raw_trajectories.json` retain all
observations; `test_model.py` contains the five implementation tests.

Run tests here with `python -m unittest test_model.py`. For a fresh exact
protocol execution, copy this directory and its two parent table/field
dependencies, remove only the copied output `proof.json`, `RESULTS.json`, and
`raw_trajectories.json`, and run `python proof.py` then `python validate.py`.
Preserve the original observations and source/protocol hashes. Runners refuse
to overwrite outputs.

The established closure is periodic-orbit existence for the named isolated
approximate field, with recurrent crossings of the chosen section and finite
BP compatibility. Global-cycle uniqueness, stability rates, nondegenerate
Hopf analysis, contact-zero amplitude guarantees, coupled-network behavior,
full financial-field approximation, long-horizon gradient quality, and
learning or hardware advantages remain separate questions.

The two-panel figure is generated by plot.py using only retained raw samples; no additional integration is performed. Both gains and their complete finite traces are shown.
