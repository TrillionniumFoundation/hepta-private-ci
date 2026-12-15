# Exact moving-boundary renewal flow and its derivatives

This is an extension of the repository's existing full He–Xiong value kernel, not a replacement with a generic activation. `tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py` already evaluates the financial boundary, equity, first-hit probability, discounted first-hit value, and debt. The result below concerns recurrent event flow.

## 1. Precise theorem and proof

Let `X=log V` follow `dX=mu dt+sigma dW`, `sigma>0`, and let the log boundary be `b(t)=b0+v*t`. The asset boundary is therefore `B(t)=exp(b0+v*t)`. The relative margin has constant drift `nu=mu-v` and initial distance `x0>0`.

An event occurs when the active margin first hits zero. Each event is followed by deterministic refractory duration `d>0`. **At refractory release**, reset to the current boundary plus the same relative distance `xr>0`. Subsequent Brownian increments are independent, and coefficients are identical in all active cycles.

Let `F(a,t;nu,sigma)` denote the probability of first hitting zero by time `t` from distance `a>0`, with `F=0` for `t<=0`. Then

\[
M(T)=\mathbb E N(T)=\sum_{k\ge0:T-kd>0}
F(x_0+kx_r,T-kd;\nu,\sigma).
\]

The sum is finite for `d>0`. The formula also covers `nu>0`, when a trajectory can escape and the hitting distribution is defective.

**Proof.** Event `n>=1` occurs at a time with distribution

\[
S_n=\tau_{x_0}+\sum_{j=1}^{n-1}(d+\tau_{x_r}^{(j)}).
\]

The strong Markov property of Brownian motion with constant drift gives `tau_a+tau_b'` equal in distribution to `tau_(a+b)`, including mass at infinity. Hence

\[
\Pr(N(T)\ge n)=F(x_0+(n-1)x_r,T-(n-1)d).
\]

Summing the tails of the nonnegative integer count proves the result. This is an exact expectation under the stated renewal process, not a surrogate for a hard event.

## 2. Closed form and all first derivatives

For `a,t,sigma>0`, put

\[
z_-={-a-\nu t\over\sigma\sqrt t},\quad
z_+={-a+\nu t\over\sigma\sqrt t},\quad
R=e^{-2\nu a/\sigma^2}\Phi(z_+),\quad C=\phi(z_-).
\]

Then `F=Phi(z_minus)+R`. Evaluate `R` as `exp(-2*nu*a/sigma**2+log_ndtr(z_plus))` to avoid infinity times zero. The identity

\[
e^{-2\nu a/\sigma^2}\phi(z_+)=C
\]

implies

\[
F_a=-{2C\over\sigma\sqrt t}-{2\nu R\over\sigma^2},\qquad
F_\nu=-{2aR\over\sigma^2},
\]

\[
F_t={aC\over\sigma t^{3/2}},\qquad
F_\sigma={2aC\over\sigma^2\sqrt t}+{4\nu aR\over\sigma^3}.
\]

In particular `F_nu<0`, `F_t>0`. `F_sigma` need not be positive; increased noise can delay hits under strongly negative drift.

Write `a_k=x0+k*xr`, `t_k=T-k*d`. Summing over positive `t_k`,

\[
M_{x_0}=\sum_kF_a,\quad M_{x_r}=\sum_k kF_a,\quad
M_\mu=\sum_kF_\nu,\quad M_v=-\sum_kF_\nu,
\]

\[
M_\sigma=\sum_kF_\sigma,\quad
M_T=\sum_kF_t,\quad M_d=-\sum_k kF_t.
\]

`M_T` is the continuous expected event rate. `M` can exceed one and must not be conflated with first-hit probability, active occupancy, or current refractory probability.

### Stability of the distance derivative

For strongly negative drift, the direct formula for `F_a` subtracts nearly equal terms. Set `A=a/(sigma*sqrt(t))`, `B=-nu*sqrt(t)/sigma`, `w=A+B>0`, and normal Mills ratio `m(w)=Phi(-w)/phi(w)`. Then

\[
F_a=-{2C\over\sigma\sqrt t}\{A\,m(w)+[1-wm(w)]\}.
\]

Both bracketed terms are positive. Use `m(w)=sqrt(pi/2)*erfcx(w/sqrt(2))`, with the asymptotic expansion `1-w*m(w)=w^-2-3w^-4+15w^-6-...` when cancellation matters. A controlled parameter box can instead check the direct expression's absolute error explicitly.

The current implementation uses the Mills form for `w=-z_plus>0`.
For `H(w)=1-w*m(w)` it uses 21 alternating terms when `w>=16`.
The integral `H(w)=w^-2*integral_0^infinity u*exp(-u)*exp(-u^2/(2*w^2)) du`
and the alternating Taylor remainder give a truncation bound by the first
omitted term. Relative to `w^-2*(1-3/w^2)`, that bound is at most
`1.525e-24` for `w>=16`. This is a real-arithmetic truncation bound; floating
evaluation, `erfcx`, and conditioning still require separate checks.
Keeping H and scaled signed derivatives in log form avoids erasing a
representable derivative merely because its unscaled Gaussian density underflows.

For the discounted first hit, exponential tilting gives
`G(x,t;nu,sigma,q)=exp[-x*(nu+kappa)/sigma^2]*F(x,t;-kappa,sigma)`,
where `kappa=sqrt(nu^2+2*q*sigma^2)`. When `nu<0`, evaluate the exponent rate as
`2*q/(kappa-nu)`; subtracting nearly equal `kappa+nu` first loses the discount
in the small-noise limit. Near deterministic contact, the standardized Gaussian
distance additionally retains the rationalized increment
`(kappa-abs(nu))*sqrt(t)/sigma=2*q*sigma*sqrt(t)/(kappa+abs(nu))`
before adding it to the unshifted distance; rounding kappa first loses this
small but observable contribution. This corrected implementation preserves the known
deterministic-limit counterexample rather than clipping a bad probability.

## 3. Regularity despite changing sum length

For fixed `a>0`, `F(a,t)` and all parameter/time derivatives vanish faster than any polynomial as `t` tends to zero from above; the Gaussian exponent contains `-a^2/(2*sigma^2*t)`. The extension by zero to `t<=0` is smooth. On a compact neighborhood with `x0,xr,d,sigma>0`, only finitely many summands are nonzero. Therefore `M` is `C^infinity`, including at `T=k*d`, where a new computational term enters. No derivative of the integer sum limit is needed because the entering term is flat.

This proves interior smoothness, not uniform conditioning as volatility, reset distance, or refractory time approaches zero. The zero-noise limit restores a sharp timing threshold.

## 4. Chain rule back to the existing financial kernel

For the source GBM, `mu=r-delta-sigma^2/2`. Hence

\[
\nu=r-\delta-\sigma^2/2-v,\qquad
{dM\over d\sigma}=M_\sigma-\sigma M_\nu
\]

before adding any boundary/reset parameter dependence. If `x0=log(V0/B0(theta))`, add

\[
M_{x_0}\left({dV_0\over V_0}-d\log B_0\right).
\]

The financial kernel already provides `B0(theta)` and its Jacobian. Add `M_xr*d xr` if reset distance also depends on those parameters. This gives a concrete bridge rather than duplicating the existing financial implementation.

## 5. Independent distribution and asymptotic checks

Define `A_n=F(x0+(n-1)*xr,T-(n-1)*d)`. Then

\[
\Pr(N=0)=1-A_1,\quad\Pr(N=n)=A_n-A_{n+1}\ (n\ge1),
\]

\[
\mathbb E N^2=\sum_{k\ge0}(2k+1)F(a_k,t_k),\quad
\operatorname{Var}N=\mathbb E N^2-M^2.
\]

These give positivity, normalization, and moment checks. Count support is at most `ceil(T/d)` because every active passage takes strictly positive time.

For Laplace parameter `s>0`, define

\[
\psi_x(s)=\exp[-x(\nu+\sqrt{\nu^2+2\sigma^2s})/\sigma^2].
\]

Then

\[
\widetilde{M'}(s)={\psi_{x_0}(s)\over1-e^{-sd}\psi_{x_r}(s)},\qquad
\widetilde M(s)={\psi_{x_0}(s)\over s[1-e^{-sd}\psi_{x_r}(s)]}.
\]

For `nu<0`, the long-run expected rate is `1/(d+xr/(-nu))`. At `nu=0` the interarrival mean is infinite and the long-run rate is zero. For `nu>0`, the total expected count is finite:

\[
M(\infty)={e^{-2\nu x_0/\sigma^2}\over1-e^{-2\nu x_r/\sigma^2}}.
\]

The long-run rate has a kink at zero drift even though each finite-time mean is smooth. A stationary-limit training objective therefore has a different regularity problem.

## 6. Scope restrictions relevant to the audited repository

1. The boundary is affine in **log coordinates**. A boundary linear in asset value does not have constant log speed.
2. Reset is relative to the boundary at **refractory release**. Fixed absolute reset, or a state frozen immediately after a hit while the boundary moves, changes the next distance. It can depend on the random preceding hit time, invalidating this convolution formula.
3. Coupled feedback, nonlinear boundaries, varying diffusion, content-dependent cycle parameters, and adaptive reset rules are outside the theorem. Piecewise-constant approximations must propagate the complete active/refractory law between slabs; arbitrary point resets at slab boundaries are not exact.
4. R12 uses two exponential recovery phases, an **Erlang-2** distribution, not deterministic delay. Its continuum renewal transform has denominator `1-[kappa/(kappa+s)]^2*psi_xr(s)`. In time, the kth term convolves `F(x0+k*xr,T-u)` with a Gamma(2k,kappa) recovery density. Do not call the deterministic-delay theorem an exact solution of the existing Erlang chain.
5. This recurrent-count closure does not itself make equity a restoring force or risk a regenerative force. It supplies a mathematically closed event process; content transfer, task learning, multimodal scale, and efficiency require separate evidence.

## 7. Source audit anchors

He and Xiong, *Rollover Risk and Credit Risk*, *Journal of Finance* 67(2), 2012, 391–430, DOI <https://doi.org/10.1111/j.1540-6261.2012.01721.x>; author PDF <https://www.princeton.edu/~wxiong/papers/rollover.pdf>. Check source Eqs. (8)–(9), (11)–(12), and (A7). Equity obeys value matching and zero derivative at default. Debt uses recovery and maturity boundary values. There is no independent panic-put force law, and equity does not drive the source asset GBM. The renewal theorem above is our independent extension, not a theorem attributed to the finance paper.

The existing Python kernel's algebra for the original first-hit functions, rationalized exponent roots, smooth-pasting denominator, and near-boundary equity recurrence agrees with those equations on inspection. Its Gaussian quadrature for removable singularities and mixed-precision path remain numerical approximations/conventions; local derivative tests are not a proof of global optimality. Its explicit acknowledgment that the default-probability extension is non-C1 is correct.

