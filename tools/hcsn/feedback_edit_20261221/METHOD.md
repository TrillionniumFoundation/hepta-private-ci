# Four-point forward feedback on a retained effective-coefficient direction

This adaptive experiment follows the negative
[v3 result](../reachable_inverse_20261221/RESULT_REPORT.md). It uses the retained
regression from v3's smallest registered trajectory scale, .125. It does not
rebuild the head targets, forced paths or regressions. The new hypothesis is
that reversing this retained coefficient displacement may improve the true
task objective. The v3 observations do not prove that hypothesis.

## 1. The exact path and its admissibility

Let c0 contain the raw model's 32 **effective** upper-cell coefficients, ordered
as in the v3 protocol, and let c3 be the retained candidate-3 regression result.
Define

\[
D=c_3-c_0,\qquad c(\tau)=c_0+\tau D,\qquad
\tau\in\{-1,-.5,-.25,-.125\}.
\]

These are effective-coordinate interpolations/extrapolations. Interpolating the
raw softplus parameters would produce a different curve. Only the same 32 raw
indices may change after the effective gains are converted back with stable
inverse softplus. The 90 readout parameters, lower layer and all initial
boundaries remain fixed.

For a gain coordinate with D_j>0, a negative step remains above g_min precisely
when `abs(tau)<=(c0_j-g_min)/D_j`. For D_j<=0 a negative step increases or leaves
that gain. Check all eight gains before constructing any model; do not clip.

Read-only arithmetic on the retained v3 coefficients gives:

| tau | Minimum effective gain | Norm of effective displacement |
| ---: | ---: | ---: |
| -1 | .4040517399968685 | .07891987931351922 |
| -.5 | .4041843364309720 | .03945993965675933 |
| -.25 | .4042506346480238 | .01972996982837966 |
| -.125 | .4042837837565497 | .00986498491419018 |

All are well above `g_min=1e-8`. The limiting negative gain step magnitude is
about 500.8739, so none of these four points is near the gain constraint.
`max(abs(D))=.053227340693683844`, and its smallest nonzero component is
`4.317669743569841e-5`. All 32 effective coordinates change at all four points.
The minimum over coordinates of `abs(D_j)/ULP(c0_j)` is approximately `3.38e11`.
This rules out a parameter change lost merely to rounding;
it does not prove distinguishable outputs on every input or an improved loss.

## 2. What the observed positive-step failure implies

Let F(tau) be mean CE from a fresh original free rollout on the fixed 256-example
fit panel. V3 provides F(0) and F(+1) for this path, with F(+1)>F(0).
That endpoint comparison does not determine the sign of F'(0). The smooth
counterexample `F(tau)=tau^2` has the same positive-step observation and worsens
at every nonzero negative step.

Even if F'(0)>0 were separately known, only sufficiently small negative steps
would be guaranteed to decrease F. For example, `F(tau)=tau^2+.01*tau` has
F'(0)>0 while all four registered negative points have higher values than F(0).
No numerical radius follows without additional verified derivative control.

The measured logit/feature **finite chord** is a different object. If f(c)
denotes the feature readout and g_f its head CE gradient at c0, then

\[
g_f^T[f(c_0+D)-f(c_0)]
=\int_0^1 g_f^T J_f(c_0+tD)D\,dt.
\]

A positive integral need not give the sign of its integrand at zero. Neither
that chord nor F(+1)-F(0) is being used as an established local parameter
derivative. The experiment does not estimate a central finite-difference slope.

For the real finite-grid model, positive gains and the existing C2 composition
give continuity near tau=0. The stored baseline has no top-two logit ties:
its smallest top-two margin is `.0035838945837869396`, at source sample 789.
Continuity therefore gives some neighborhood in which all baseline predictions
remain unchanged. Its size is unknown; it cannot justify any of the four
chosen steps without evaluating them.

## 3. The regression surrogate and the true task are different objectives

All four upper-cell gain active sets in retained candidate 3 were inactive.
In standardized regression coordinates, write
`delta=diag(column_scales)*D` for each cell and `H=G_normalized+lambda_drive I`.
In exact arithmetic its ridge stationarity gives

\[
J(\tau)-J(0)=(\tau^2-2\tau)\,\delta^TH\delta.
\]

Thus reversing the direction increases that registered regression objective.
The recorded KKT residuals quantify finite solve accuracy. V4 is a true-task
forward feedback test of a retained surrogate direction; it is not a continuing
descent method for the forced-drive regression. Only fresh task evaluations can
establish whether this reversal is useful.

With the same four-forward budget, a bidirectional small-step design would
answer a different question about local slopes. Without an independently known
error bound, finite differences would still not prove the derivative sign.
No universally better four-point design follows from the existing endpoint
observation alone. V4 freezes one finite, reviewable hypothesis rather than
assuming a smoothness constant, unimodality or a convergence theorem.

## 4. Actual acceptance and cost

Evaluate the four declared feasible candidates with the unchanged original
forward. Acceptance requires mean fit CE below the original baseline by the
registered tolerance and correct count no lower than 195. Choose among passing
candidates using the frozen rule; if none passes, retain the original model.
No unobserved step or interpolated prediction can be accepted.

The four fit candidates alone require 4*256=1024 new example forwards. Any
baseline reevaluation, patch/inspection, artifact handling and final 1495-example
development evaluation have their own recorded costs. Reusing the stored
direction does not make its generation free: cumulative experimental cost
includes v2 and v3 failures, reachability and regression work. This package must
distinguish incremental v4 cost from that cumulative cost.

The choice of the direction and its reversal follows observed v3 results and
is explicitly adaptive. The development examples are already exposed. This
is not evidence of independent generalization, a derivative-free convergence
theorem, a local first-order descent claim, or a training-speed advantage.

## 5. Read-only decomposition of the observed v3 failure

This analysis uses only v3's retained
[results archive](../reachable_inverse_20261221/RAW_RESULTS.zip): raw parameters,
initial/candidate feature-logit CSVs, target records and adjusted target CSV,
COLLOCATION and REGRESSION statistics. No model was replayed. Baseline fit CE is
`.8309538351994306`, with 195 correct examples.

For a sample, let l0 be its stored original logits and delta the retained
beta-adjusted feature direction. At scale s, set `l_target=l0+W^T*(s*delta)`,
as the target diagnostics do. Define `e=l_free-l_target` and
`p_target=softmax(l_target)`. Then exactly

\[
\begin{aligned}
CE(l_{\rm free},y)-CE(l_0,y)
={}&[CE(l_{\rm target},y)-CE(l_0,y)]\\
&+(p_{\rm target}-e_y)^T e
+KL(p_{\rm target}\Vert p_{\rm free}).
\end{aligned}
\]

This separates target improvement, a signed realization term linear in logit
discrepancy, and a nonnegative softmax-curvature remainder.

| v3 scale | Target CE change | Linear realization term | KL remainder | Actual free CE change |
| ---: | ---: | ---: | ---: | ---: |
| 1 | -.0215793540 | +.0217543709 | +.0008783660 | +.0010533830 |
| .5 | -.0108826688 | +.0112957324 | +.0003798301 | +.0007928936 |
| .25 | -.0054646547 | +.0057901627 | +.0001412653 | +.0004667733 |
| .125 | -.0027381661 | +.0029464710 | +.0000470732 | +.0002553780 |

The floating-point identity residual is at most `1.17e-15`; every free candidate
has 194 correct examples. The signed logit term predominates in this
decomposition. This does not exclude nonlinear body feedback as its cause:
KL measures head softmax curvature, not parameter-to-feature curvature.

For any finite discrepancy the strict mathematical bounds are

\[
0\le KL(p_{\rm target}\Vert p_{\rm free})
\le[\max_j e_j-\min_j e_j]^2/8,
\]

\[
CE(l_{\rm free},y)-CE(l_{\rm target},y)\le\max_j e_j-e_y.
\]

For the first bound, the second derivative along the logit segment is the
variance of e under intermediate softmax probabilities. A variable in an
interval of width R has variance at most R^2/4; integrating the Taylor remainder
gives R^2/8. These bounds preserve common-logit-shift invariance and need no
body Lipschitz assumption.

Actual/desired feature displacement cosines are `.06797, .05131, .04538, .04296`.
At scale .125, actual feature displacement RMS is `.0015869537`, compared with
target RMS `.0007732834`; its projection onto the target is only `.08816` of
that target vector. The baseline-head-gradient inner product with the actual
feature chord is `+.0002133991`, compared with `-.0027440106` for the requested
chord. These are measured readout discrepancies, not estimates of F'(0).

## 6. What the retained force-fit statistics establish

Each upper cell has saved `G=X^T X`, `g=X^T y`, `t=y^T y` and M=20480 rows.
Its squared residual at any retained effective coefficient c is

\[
R(c)=c^TGc-2c^Tg+t.
\]

This gives fitted and original-anchor residuals on the **same forced states**,
and separates data-fit MSE from the standardized ridge penalty. Force-unit MSE
must not be added directly to a CE change as if they were the same loss.

| v3 scale | Sum of four anchor MSEs | Sum of fitted MSEs | Unconstrained minimum MSE sum |
| ---: | ---: | ---: | ---: |
| 1 | .2008800358 | .1845576756 | .1569112481 |
| .5 | .0741706689 | .0667356009 | .0551070440 |
| .25 | .0281568760 | .0251522969 | .0205764118 |
| .125 | .0101876669 | .0091103351 | .0074724172 |

The registered fit removes about 8.13--10.67 percent of the original forced-drive
residual energy. Even unrestricted linear least squares leaves a large residual:
these targets do not lie in the eight-column design space of each upper cell.
At scale .125 its solutions also have negative Risk gains for cells 5 and 6,
so they are not admissible substitutes. An additional offline positive-gain,
zero-ridge quadratic calculation gives MSE sum `.0079368801`; that is a
surrogate diagnostic, not a tested model.

### Aggregate rounding bounds

Quadratic forms were recomputed by treating saved binary64 values as exact
rationals. Remaining uncertainty comes from original accumulation of row
products. For standard binary64 rounded arithmetic, let
`u=2^-53`, `eta=2^-1075`, `n=2M+2`, and

\[
\gamma=\frac{nu}{1-nu},\quad\zeta=\frac{n\eta}{1-nu},\quad
U_j=\frac{\widehat G_{jj}+\zeta}{1-\gamma},\quad
U_y=\frac{\widehat t+\zeta}{1-\gamma}.
\]

U_j and U_y bound true sums of squares; zeta covers subnormal absolute rounding.
With `L=sum(abs(c_j))`, an all-rational upper bound is

\[
|R(c)-\widehat R(c)|\le E(c)
=2\gamma\left[L\sum_j|c_j|U_j+U_y\right]+\zeta(1+L)^2.
\]

This follows from the rounded-dot-product bound
`abs(fl(sum ab)-sum ab)<=gamma*sum(abs(ab))+zeta`, Cauchy--Schwarz, and
`(x+y)^2<=2(x^2+y^2)`. Its scope is the finite collocation row values produced
by the execution under standard rounded accumulation, not ideal continuous
neuron trajectories.

For an approximate least-squares vector c*, exact-rational LDL checks establish
`G_hat-m0 I` positive definite. Entrywise Gram error at most
`gamma*max(U_j)+zeta` then gives a positive lower bound m on the true Gram
eigenvalues. If h bounds `norm_infinity(G c*-g)`, completing the square yields

\[
\widehat R(c^*)-E(c^*)-8h^2/m
\le\min_c R(c)\le\widehat R(c^*)+E(c^*).
\]

For scale .125 the sum of four minimum MSEs lies in the outward-rounded interval
`[.0074724148,.0074724197]`. It excludes zero by a large margin, even without
ridge or gain constraints. This is a limitation of the saved forced regression
problems, not impossibility of task improvement through other coefficient moves
or another target construction.

## 7. Limits imposed by the saved observations

COLLOCATION retains aggregate statistics and a maximum forced feature error,
not each time-local residual or law. Row permutations preserve those aggregates
while removing temporal placement. They cannot identify local amplification
or reconstruct full free/forced path error. Feature CSVs show means and final
boundaries, not intermediate trajectories or population densities.

The saved maximum forced feature error is below `4.43e-16` for scale one. A
feature error bounded by eta_f in infinity norm changes fixed-head CE by at most
`eta_f*max_j norm_1(W[:,j]-W[:,y])`. Actual stored free-logit differences include
head reconstruction roundoff; its measured discrepancy is below `3.46e-15`.
Neither missing temporal information nor rounding is replaced by an assumed
body Lipschitz constant.
