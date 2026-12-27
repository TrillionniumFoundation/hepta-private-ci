# A physically reachable external trajectory and a distinct shared-control question

This is an adaptive follow-up to the original 64-step experiment. The original
target pairs were subsequently found outside the fixed geometry image. Its
targets, results, optimizer and forward/reverse cost comparison remain unchanged.
The present formulas and budget are fixed in `PROTOCOL.json` before generation
or fitting. This note establishes what the new construction does and does not
settle; a favorable empirical outcome is not an assumption.

## 1. Frozen discrete cell

Write the state as `(x_t,v_t,b_t)`, step size as `h>0`, and the held physical
control as `(u_t,bar_b_t)`. The frozen `MovingImplicit` update is

\[
 b_t=b_{t-1}+\beta(\bar b_t-b_{t-1}),\qquad
 \beta=-\operatorname{expm1}(-\lambda h)\in(0,1],
\]

\[
 v_t=\frac{v_{t-1}+h\epsilon x_t}{1+h\epsilon\gamma},\qquad
 \frac{x_t-x_{t-1}}h=u_t-\kappa x_t-Ac(x_t;b_t)-BP(x_t;b_t)-v_t.
\]

Here `c` and `P` are the existing normalized Call and regenerative Risk fields,
with the existing clipped extensions. They are not newly identified vanilla
option values. The raw boundary control is a logit:

\[
 \bar b_t=b_-+(b_+-b_-)\sigma(\ell_t).
\]

The frozen operator checks a uniform positive slope for its scalar implicit root.
Therefore, for each finite drive and admissible held boundary, the mathematical
root is unique. The executed numerical root is still an approximation to that
root. This experiment does not replace that distinction with a floating-point
formal proof.

## 2. Explicit target construction

There are `T=64` time indices `t=1,...,64`. The input is the exact saved parent
array with rows `(sin(.13t),cos(.07t))`. Let `m0=x0-b0=.3`, with the parent initial
state `(-.2,-.2,-.5)`. Independently prescribe

\[
 m_t=m_0+(1-e^{-th})[.45+.06\sin(.13t)-.025\cos(.07t)-m_0],
\]

\[
 \bar b_t=b_-+(b_+-b_-)[.5+.2\sin(.09t)].
\]

The held boundary ratio lies in `[.3,.7]`, strictly inside `(0,1)`. Starting with
the fixed initial state, use the actual boundary relaxation above, put
`x_t=b_t+m_t`, and use the actual recovery recurrence to construct `v_t`.
Finally define

\[
 u_t=\frac{x_t-x_{t-1}}h+\kappa x_t+Ac(x_t;b_t)+BP(x_t;b_t)+v_t,
 \qquad \ell_t=\log\frac{\bar b_t-b_-}{b_+-\bar b_t},
\]

and give the learner the two numeric output goals

\[
 y_t^*=(m_t,P(x_t;b_t)).
\]

These formulas are a causal inverse-dynamics construction. All boundaries stay
inside the invariant box by convexity. At every step, the constructed endpoint
lies strictly between the endpoints obtainable with `bar_b=b_-` and `bar_b=b_+`.
The logit is finite, and the drive is finite for this finite trajectory.
Substitution satisfies the discrete equations; uniqueness of the implicit root
then gives an exact realization in real arithmetic with separate controls at
each time. The implementation checks this using a **free replay**: step `t`
consumes the preceding solved replay state, not the prescribed state. State,
output and equation residuals are reported against the fixed `1e-10` tolerance.

No hidden shared teacher parameters generate the targets. The prescribed
boundary and margin determine a per-time physical control witness, which is
retained explicitly. The training model starts from the original parameters,
not from a fit to that witness. This is a synthetic physically informed target,
not a real dataset or an independently validated task distribution.

## 3. Shared controls and the precise meaning of the range residual

Let `X` have rows `(input_1,input_2,1)` and let `Theta` be a `3 by 2` matrix.
The learner's raw controls must satisfy `U=X Theta`. With row-major
vectorization, define

\[
 F=X\otimes I_2,\qquad M=K\otimes I_2,\qquad
 K=\begin{pmatrix}0&0&1\end{pmatrix}.
\]

Both intercepts are retained. If the columns of `Q` span `ker M`, every allowed
parameter change is `vec(Delta Theta)=Qz`. Given the initial `Theta0`, exact
realization of the prescribed raw control matrix `U*` is equivalent to

\[
 \operatorname{vec}(U^*-X\Theta_0)\in\operatorname{range}(FQ).
\]

The experiment reports the ordinary numerical least-squares residual for this
linear range condition, its resolved rank, singular values, condition and normal
equation residual. This calculation is a diagnostic only. Its solution is never
used as training initialization or as a replacement for the output objective.

There is a useful stronger interpretation **for exact equality**, owing to the
fixed identity head and the already proved injectivity of the margin/Risk map.
For every admissible `b`, fixing the margin and Risk uniquely determines `(x,b)`.
Thus exact zero output SSE on all 64 times uniquely determines the prescribed
`(x_t,b_t)`. The fixed initial recovery and the recovery recurrence then uniquely
determine `v_t`. The implicit equation uniquely determines `u_t`, and `beta>0`
uniquely determines the held boundary. The sigmoid is one-to-one on finite
logits, so it also uniquely determines `ell_t`. Consequently, in exact
arithmetic the range condition above is **necessary as well as sufficient** for
zero SSE in this retained shared affine control class.

This exact equivalence does not turn a computed binary64 residual into a proof
of exact nonmembership. It also does not make that raw-control residual an
output-SSE lower bound, a global optimization result, or an assessment of other
heads, control features, additional cells or additional layers. A finite
per-time realization and a finite-dimensional shared realization are distinct
questions. This note does not assert that training reaches the best shared fit.

## 4. The unchanged fitting rule and its limited claims

The frozen parent computes six forward sensitivity columns through the entire
64-step actual implicit recurrence. It forms the retained projected Jacobian,
takes a damped Gauss-Newton direction, clips its Euclidean length, and checks
actual free-run candidate SSE with the same Armijo and resolved-decrease rule.
The budget is eight iterations, damping `.001`, trust radius `1`, Armijo
`.0001`, at most sixteen halvings, and minimum decrease `1e-12`. Early rejection
may end training before eight accepted changes; it is retained as an outcome.

This is a derivative-based forward-mode/Gauss-Newton method. It does not call
the cell pullback, but it does use gradients. No new derivative method, generic
deep-network credit assignment solution, speed advantage, spiking advantage or
generalization result follows from this trial.

The objective is total squared error across both output channels and all times.
Decreasing this sum need not decrease each channel. The saved record therefore
keeps initial and final margin SSE, Risk SSE and total SSE separately, including
every worsened channel. Passing the procedural qualification does not require
either channel to improve. Fixed zero-input actions are preserved by the two
retained intercepts; an additional 16-step actual retained trajectory is replayed
before and after fitting. This is not a claim of retaining arbitrary other inputs.

## 5. Work and provenance

The runner records target construction, model setup, one physical witness replay,
the linear shared-range solve, every linearized training pass, every candidate
replay, the final replay and both retained replays. Successful steps' root counts
are recorded directly. If a step fails internally, its missing root cost is
reported as unknown rather than counted as zero. A separate wrapper verifies
step/root counts and counts Call/Risk channel evaluations, model cost inversions
and cost-excess evaluations. Geometry endpoint checks are counted separately.

The expected phase-channel count is the successful root evaluations plus three
post-root calls per completed step, one call per local Jacobian, and one call per
analytic target time. No uncounted finite-difference or diagnostic training run
is performed. Wall time is an implementation observation only.

The source record binds the nine parent sources, four new prespecified files and
the parent JSON/NPZ bytes. A new output directory is mandatory. Failure is
preserved; neither a channel worsening nor a nonzero shared-control residual
permits changing the formulas or optimizer budget after observing this run.
