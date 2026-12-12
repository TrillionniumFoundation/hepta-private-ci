# A C1 risk channel with an explicit source and a shared reset QVI

## Result and scope

A smooth risk channel can be constructed on the same Brownian generator,
threshold and reset contract as the new Call benchmark. It has both value
matching and zero boundary derivative. Its probabilistic meaning is the
discounted event count **plus a specified nonnegative running risk reward**.
It is not the original He–Xiong put, a first-hit probability, or the pure
discounted event count.

Moreover, the two channels can enter a single explicitly declared impulse
control objective whose optimal boundary is unchanged for every nonnegative
risk-penalty parameter. The smooth risk channel is the negative sensitivity
of that optimized objective to this penalty. This is an inverse reward
construction: the source is designed using the base boundary. It does not
solve an arbitrary NDU objective or prove a training advantage.

The reference Call QVI is in `../../math_work/new_free_boundary/model.py`
relative to this directory; the validation code locates that module explicitly
and records its hash. The model here is otherwise self-contained NumPy.

## 1. Generator, stopping rule and first-hit field

Let

\[
\mathcal L=\mu\partial_x+\tfrac12\sigma^2\partial_{xx},
\qquad \sigma>0,\quad r>0.
\]

At `x<=b`, an event occurs immediately. After a refractory period `tau>=0`,
the process is restarted at the fixed physical state `a`. It earns no running
reward while refractory. Put

\[
\kappa=\frac{\mu+\sqrt{\mu^2+2r\sigma^2}}{\sigma^2}>0,
\qquad \delta=e^{-r\tau},
\qquad H(x)=e^{-\kappa(x-b)}\quad(x>b),
\]

with `H=1` on the stopping region. Thus `(r-L)H=0` on continuation, and `H`
is the discounted first-hit transform. A stable algebraically equivalent
formula is used for negative drift.

Define

\[
\psi(x)=2H(x)-H(x)^2,
\qquad D_\psi=1-\delta\psi(a),
\qquad A=D_\psi^{-1},
\qquad R(x)=A\psi(x).
\]

Since `psi(b)=1` and `psi'(b+)=0`, constant extension into `x<=b` is C1.
It is generally not C2: the right second derivative is `-2 kappa^2` for
`psi`, whereas the left second derivative is zero.

The reset boundary identities are

\[
R(b)=1+\delta R(a),\qquad R'(b+)=R'(b-)=0.
\]

### Admissible branches

If `a>b`, then `0<H(a)<psi(a)<1`; any nonnegative refractory delay is
admissible. In particular, zero delay requires a **strictly positive reset
gap**, so the next Brownian excursion starts inside continuation.

If `a<=b`, the release triggers another event immediately. Positive delay is
then necessary, and

\[
R(a)=R(b)=\frac1{1-e^{-r\tau}}.
\]

This counts the deterministic sequence of events after successive refractory
periods when the process is released into stopping. If `tau=0` and `a<=b`,
there are infinitely many immediate events and the denominator vanishes;
the implementation refuses this branch.

The denominator is evaluated stably as

\[
D_\psi=(1-\delta)+\delta(1-H(a))^2
\]

when the reset gap is positive. As zero-delay gap `g=a-b` tends to zero,
`D_psi ~ kappa^2 g^2`; values and sensitivities can become large. A caller may
declare a positive minimum denominator. The code refuses a candidate below
that threshold rather than saturating its value.

## 2. The source is essential

Using `.5 sigma^2 kappa^2-mu kappa=r` gives

\[
(r-\mathcal L)\psi
=(r+\sigma^2\kappa^2)H^2.
\]

Therefore the actual running risk reward for `R` is

\[
\boxed{g_R(x)=A(r+\sigma^2\kappa^2)H(x)^2\ge0.}
\]

For the joint control problem below, this source is extended into `x<=b`
using `H=1`. Under the prescribed reset policy the process spends zero active
time there, but the extension matters when testing alternative stopping
choices in the QVI. It remains a constant positive source on that region.
There is still no source payment during the refractory interval.

Let `T_n` be event times and let `active` exclude the refractory intervals.
Then the value under this reset policy is

\[
R(x)=\mathbb E_x\!\left[
 \sum_n e^{-rT_n}
 +\int_{\mathrm{active}}e^{-rt}g_R(X_t)\,dt\right].
\]

### Why this is not an artificial first-hit transform

The genuine renewal coefficient is `delta H(a)`, not `delta psi(a)`. Let
`B(x)` be the killed resolvent of the source `g_R`, i.e. its expected reward
before the first event. Actual renewal gives

\[
R(a)=\frac{B(a)+H(a)}{1-\delta H(a)},
\qquad
R(x)=B(x)+H(x)[1+\delta R(a)].
\]

Here `B(x)=A[H(x)-H(x)^2]`. Substitution produces `R=A psi` and its stated
normalization. This is the identity checked by the independent integral
oracle; it does not reuse the proposed `psi` denominator as a renewal rule.

If one instead keeps the unscaled source
`g_psi=(r+sigma^2 kappa^2)H^2`, ordinary renewal gives

\[
V_{unscaled}(x)=\psi(x)
+\frac{\delta H(x)\psi(a)}{1-\delta H(a)},
\]

whose right boundary slope is

\[
V'_{unscaled}(b+)=
-\frac{\kappa\delta\psi(a)}{1-\delta H(a)}.
\]

It is generally nonzero. Thus omitting the source normalization breaks the
desired smooth fit. This negative control is retained in the results.

Pure discounted event count is instead
`J(x)=H(x)/(1-delta H(a))`; it remains a distinct field. In fact `R>=J`
because the additional running reward is nonnegative.

## 3. Same generator, same reset, same optimal boundary

The base benchmark maximizes discounted running reward `q X_t`, with `q>0`,
event cost `c>0`, and the same refractory/reset rule. Its optimized value
`U`, boundary `b` and intervention value `I=U(b)` satisfy

\[
\max\{\mathcal LU-rU+qx,\;-c+\delta U(a)-U\}=0.
\]

Its continuation advantage is

\[
C(x)=U(x)-I
=\frac q{r\kappa}\left[
 \kappa(x-b)+e^{-\kappa(x-b)}-1\right]\quad (x>b),
\]

and is zero in the stopping region. This is also C1 across the boundary.

Freeze this base contract, its optimized `b`, and the source `g_R` above.
For any `lambda>=0`, set

\[
W_\lambda=U-\lambda R,
\quad f_\lambda(x)=qx-\lambda g_R(x),
\quad c_\lambda=c+\lambda.
\]

Then the **same boundary** solves the new declared objective:

\[
\boxed{\max\{\mathcal LW_\lambda-rW_\lambda+f_\lambda,
 -(c+\lambda)+\delta W_\lambda(a)-W_\lambda\}=0.}
\]

To verify this, the intervention value is

\[
-(c+\lambda)+\delta[U(a)-\lambda R(a)]
=I-\lambda R(b)=W_\lambda(b).
\]

The continuation advantage is

\[
W_\lambda(x)-W_\lambda(b)
=C(x)+\lambda[R(b)-R(x)]\ge0.
\]

On `x>b`, the continuation equation vanishes because both source equations
hold. On `x<=b`, `U=I`, `R=A`, and the continuation residual is

\[
qx-rI-\lambda A\sigma^2\kappa^2\le0,
\]

using the base stopping inequality. Both first derivatives are zero at the
boundary, so there is no derivative-jump local-time term in verification.
The values have at most linear growth plus a bounded risk correction, and
the discounted Brownian transversality used by the base benchmark remains
applicable. These observations give the usual impulse-control upper bound
for admissible policies and equality for the threshold policy.

This construction covers the release-into-stopping branch as well. In that
case `W(b)=-(c+lambda)/(1-delta)` and the process repeats events after positive
refractory waits.

### The risk channel is an objective sensitivity

For the frozen base boundary and preconstructed source, the threshold policy
is optimal for every nonnegative `lambda`. Consequently

\[
\frac{\partial W_\lambda^*(x)}{\partial\lambda}=-R(x)
\]

(right derivative at zero). This parameter changes the event cost **and**
running risk penalty together. It is not a claim about changing only the
original reset cost `c`; the base problem's pure cost sensitivity remains
the nonsmooth event-count field. Changing the base contract also changes
the designed source and must include those additional derivatives.

The risk-only field is policy evaluation. It does not solve its own
maximization QVI: its stopping-region continuation residual is
`+A sigma^2 kappa^2`, and its active-region intervention obstacle is
`A-R>0`. The shared objective above is the relevant global optimization
statement. It is made possible by an explicit reward contract, not by
relabeling a probability.

### State smoothness and event bookkeeping

C1 dependence on the state does not say an unaugmented `R(X_t)` has no jump
when the physical state resets. The Bellman identity accounts for an event
payment and refractory continuation. The discounted accumulated reward plus
discounted remaining value has cancelling jumps at an event, since
`R(b)=1+delta R(a)`. A continuous communication signal based on such an
augmented quantity must retain this bookkeeping; removing it would change
the semantics.

## 4. Independent validation

`integral_oracle.py` does not import the closed-form model. It integrates the
inverse-Gaussian first-hit density to obtain `H`, integrates the killed
Brownian Green kernel against the declared running source, and then uses
the genuine `delta H(a)` renewal factor. For the shared objective it also
integrates `qx-lambda g_R` and applies event cost `c+lambda` directly.

The Green kernel for margins `y,z>0` is

\[
G_r(y,z)=\frac{e^{\mu(z-y)/\sigma^2}}
 {\sqrt{\mu^2+2r\sigma^2}}
\left[e^{-\alpha|z-y|}-e^{-\alpha(z+y)}\right],
\qquad\alpha=\frac{\sqrt{\mu^2+2r\sigma^2}}{\sigma^2}.
\]

Quadrature is split at `z=y`. Stable exponentials avoid cancellation at the
absorbing endpoint. The source amplitudes are explicit oracle inputs, so its
contract matches the proposed reward rather than silently changing it.

| Executed check | Result |
|---|---:|
| Risk contracts, including `a=b` and `a<b` | 15 |
| Independent risk integral comparisons | 45 |
| Maximum scaled risk integral error | 5.93e-16 |
| Maximum hit-density Laplace integral error | 3.33e-16 |
| Maximum scaled active PDE residual | 3.30e-16 |
| Maximum reset value-matching residual | 1.78e-15 |
| Parameter/state finite-difference comparisons | 882 |
| Maximum scaled gradient error at step 1e-5 | 5.18e-9 |
| Shared QVI contract/penalty combinations | 39 |
| Maximum positive QVI or complementarity residual | 7.11e-15 |
| Maximum scaled complete-objective integral error | 1.70e-15 |
| Maximum scaled lambda-sensitivity error | 6.05e-12 |
| Largest absolute slope of unscaled-source negative control | 15.20 |

Zero-delay resets at or below the boundary, and a requested minimum
denominator violation, are refused. Contact finite-difference checks retain
the expected first-order approach of the central derivative at a C1 but
non-C2 join. Raw results include all contracts, gradients and source hashes.

These tests validate the operator equations and their semantics. They do
not measure benchmark task accuracy or compare training algorithms.

## 5. A precisely scoped universal approximation corollary

Define the normalized activation

\[
\phi(s)=2e^{-\max(s,0)}-e^{-2\max(s,0)}.
\]

It is C1, equals one for `s<=0`, tends to zero as `s` tends to positive
infinity, and is nonpolynomial. Its reflected form `sigma(t)=phi(-t)` is a
continuous sigmoidal function with limits zero and one at the respective
negative and positive infinities. Therefore Cybenko's Theorem 2 applies.

**Corollary.** For every compact `K` in `R^n`, every continuous `f:K->R` and
every positive `epsilon`, there exist a finite width `N` and unconstrained
real affine/output coefficients such that

\[
\sup_{x\in K}\left|
f(x)-\sum_{j=1}^N\alpha_j\phi(w_j^Tx+\theta_j)
\right|<\epsilon.
\]

On a box this follows directly after affine rescaling of the original unit
cube theorem and sign reversal of the affine weights. For an arbitrary
compact subset, extend the continuous function to a containing box, then
restrict the resulting approximation back to `K`. The positive amplitude
`A` in the physical risk field can be absorbed into output coefficients.
A fixed positive refractory delay suffices to keep that amplitude finite
for arbitrary affine thresholds and a fixed reset level; no zero-delay
reset restriction is imported into this activation-family corollary.

The assumptions allow arbitrary width and unrestricted signed affine/output
weights. The statement does not imply this property for a fixed-width,
boundary-only, full-law recurrent network with additional gain or communication
constraints. It supplies no sample, optimization or parameter-efficiency bound.

Primary source: G. Cybenko, *Approximation by Superpositions of a Sigmoidal
Function*, Mathematics of Control, Signals, and Systems **2**, 303–314 (1989),
Theorem 2 on printed page 308.
[Publisher](https://doi.org/10.1007/BF02551274),
[original paper PDF](https://papers.baulab.info/papers/Cybenko-1989.pdf).
The original theorem, not just a survey paraphrase, was checked. Browser
references for the main thread are `turn619411621view0` and
`turn783173556view0`; open them directly before citing in the final answer.

## Reproduction

```sh
OPENBLAS_NUM_THREADS=1 python qualify.py
```

`model.py` contains the value, explicit source, state derivatives, derivatives
with respect to drift/volatility/discount/boundary/reset/delay, and refractory
continuation. `RESULTS.json` records the executed hashes and complete results.
