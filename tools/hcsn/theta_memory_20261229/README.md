# Positive boundary memory for HCSN

Date: 2026-12-29. This is a CPU numerical research component, with no model
activation, pretrained model, or gradient update.

## Fixed source

Source: `TrillionniumFoundation/theta-theory` commit
`787f82f0da061dcf0d4fec34ce8143e9784610d1`, specifically
`program/clock-audit-20261228-1173/geometry/reciprocal-mode-count.zh.md`
(Git blob `17421aa1315e6f5e8e05d8263c1574e5f0bae2c9`) and
`check_reciprocal_modes.py` (blob `a4423448cd94ab2749ef59713330540ffea92dfa`).
The source chooses the reciprocal constitutive law

\[
r_\rho(t)=e^{\rho^2t}\operatorname{erfc}(\rho\sqrt t)
=\int_0^\infty e^{-\lambda t}
\frac{\rho\,d\lambda}{\pi\sqrt\lambda(\lambda+\rho^2)}.
\]

It supplies positive-window modes and the asymptotic leading memory count
`2 log(1/epsilon)^2 / pi^2` in its stated autonomous linear realization class.
Unspecified asymptotic constants are not finite tolerance guarantees. This
constitutive law is not asserted to arise automatically from its separate
mechanical model.

`from_window_parameter(A)` implements source M5. `from_tolerance(epsilon)`
adds the conservative explicit bound below. Mathematical bounds use real
arithmetic; F64 roundoff is measured separately. The source's own constructor
uses high-precision arithmetic.

## Explicit uniform error bound

For `lambda=rho^2 exp(2x)`, write

\[
K_t(x)=\frac{e^{-\rho^2t e^{2x}}}{\pi\cosh x},\qquad
r_\rho(t)=\int_{\mathbb R}K_t(x)\,dx.
\]

Choose `a=pi/6`. On the edges of the analytic strip `|Im x|<=a`, the integral
of `|K_t|` is at most `sec(a)`, uniformly for all `t>=0`: the exponential
factor has modulus at most one, and
`|cosh(x+iy)|>=cos(a) cosh(x)`. Fourier periodization and contour shifts give

\[
\left|h\sum_{j\in\mathbb Z}K_t(jh)-r_\rho(t)\right|
\le T_h=\frac{2\sec a}{e^{2\pi a/h}-1}.
\]

Retaining `-N<=j<=N` loses at most

\[
D_{h,N}=\frac{4h}{\pi}\frac{e^{-(N+1)h}}{1-e^{-h}}.
\]

This follows from `1/cosh(x)<=2 exp(-|x|)`. Let `S(t)` denote the finite sum
and `m=S(0)`. Positivity gives `0<=S(t)<=m`, and `|m-1|<=T_h+D_hN`.
Normalization therefore satisfies

\[
\sup_{t\ge0}|S(t)/m-r_\rho(t)|\le2(T_h+D_{h,N}).
\]

The constructor takes

\[
h=\frac{2\pi a}{\log(1+8\sec(a)/\epsilon)},\quad
N=\left\lceil\frac1h\log\frac{16h}
{\pi\epsilon(1-e^{-h})}\right\rceil-1.
\]

Each unnormalized budget is at most `epsilon/4`. Rates are
`lambda_j=rho^2 exp(2jh)`; weights are proportional to `h/[pi cosh(jh)]`.
The mode count is conservative. This F64 profile supports tolerances in
`[1e-12,0.1]`; unrepresentable rates or excess mode counts are rejected.

## Two distinct state laws

`step` implements `dq_j=-lambda_j q_j dt + u dt + dU`, with `y=sum w_j q_j`.
For constant `u` over a duration and a final impulse it uses

\[
q_j^+=e^{-\lambda_j\Delta}q_j
-\frac{\operatorname{expm1}(-\lambda_j\Delta)}{\lambda_j}u
+\Delta U_{\rm endpoint}.
\]

An initial impulse belongs in the initial state. This exact update avoids
explicit Euler's stiffness restriction. For initial boundary value `v` and
bounded-variation cumulative input `U`, output error is at most
`epsilon*(|v|+TV(U))`. Brownian input is not covered by this BV statement.

Weight normalization gives `r(0)=1`, **not unit DC gain**. The finite bank has
DC gain `sum_j w_j/lambda_j`. For the target kernel its finite-horizon gain is

\[
I(T)=\int_0^T r_\rho(t)dt
=\frac{r_\rho(T)-1}{\rho^2}+\frac{2\sqrt T}{\rho\sqrt\pi}.
\]

It grows as the square root of `T`. The finite bank's corresponding integral
is `sum_j w_j(1-exp(-lambda_j T))/lambda_j`, returned by
`finite_horizon_gain`. A bounded persistent input need not have bounded
output uniformly over all time under the original kernel.

`lowpass_step` is a separate law: `dq_j=lambda_j*(s-q_j)dt`. Its impulse
kernel is `sum_j w_j lambda_j exp(-lambda_j t)=-r_N'(t)`, and its DC gain is
one. With an initial state in the same range, it preserves the range of past
bounded inputs and is appropriate when
a small-gain HCSN composition needs a bounded signal gain. It does not
silently replace the original reciprocal convolution.

The uniform bound on `r_N-r` is not a pointwise derivative bound on `k_N-k`.
It nevertheless controls this lowpass on bounded-variation inputs: integration
by parts gives, for common initial value `v`,
`y(t)=s(t)+(v-s(0))*r(t)-integral r(t-u) ds(u)`. Replacing `r` by `r_N` has
error at most `epsilon*(|v-s(0)|+TV(s))`. Both kernels have unit total mass;
no Brownian-path total-variation claim is made.

For a restoring coupling `dx=(-kappa*x-g*y)dt`, `u=x`, `kappa,g>0`, the
original memory law also has storage
`E=(x^2+g sum_j w_j q_j^2)/2`, with
`dE/dt=-kappa*x^2-g sum_j w_j lambda_j q_j^2<=0`. This is a stated coupling,
not a stability result for arbitrary recurrent HCSN weights.

## Direct readout proposals

The pure function `preserved_readout_proposal` holds memory features fixed.
For edit rows `X`, retained rows `K`, readout `Theta`, and targets `Y`, an
orthonormal numerical-null-space basis `Q` gives the local problem
`X Q Z=Y-X Theta`. Least squares, optionally regularized, yields `Delta=QZ`.
The candidate is first materialized as `candidate=Theta+Delta` in F64. Retention
uses `K@candidate-K@Theta`, and the update norm uses `candidate-Theta`, so both
gates include addition roundoff. Reported target error uses `X@candidate-Y`.
Numerical reachability and finite values are checked separately; original-delta
diagnostics are labeled as linearized quantities. A separate array is returned; the
existing repository's versioned `AtomicEditor` is not replaced.

Signed readout proposals leave the positive memory dynamics intact, but their
outputs need not define a positive normalized kernel. Changed clocks,
features or recurrent trajectories invalidate fixed-row guarantees.

## Actual qualification

```sh
OPENBLAS_NUM_THREADS=1 python qualify.py --output qualification_new.json
```

Use a fresh destination. The final revision-4 run passed **42/42 numerical checks** on
local CPU F64: 39 independent spectral integrals; 12 tolerance/scale profiles
at 1,002 dates each; three source window constructions; exact partitioned
updates; 90 irregular impulses; continuous forcing; finite-horizon gains;
the separate bounded lowpass; impossible-edit controls; actual-candidate
diagnostic consistency; three large-base retention-rounding regressions; and
one isolated actual-update-norm regression.

| Check | Observed value |
|---|---:|
| Independent integral versus erfcx | `6.66e-16` maximum absolute error |
| Constant-drive partition consistency | `3.49e-16` relative state discrepancy |
| Ninety irregular impulses | `1.40e-7` error, `7.63e-6` BV budget |
| Piecewise-constant forcing | `4.09e-9` error, `1.04e-7` BV budget |
| Scalar kernel, 199 modes, 401 dates | `1.09e-8` maximum error |
| Half-life-matched single exponential | `0.258` maximum error, one state |

The last comparison uses unequal state counts and only measures approximation
of this scalar law. It establishes no foundation-training or throughput win.

The independent readout target is
`erfcx(sqrt(t))+0.05*t*(t-0.2)/(1+t)^3`. Forty fit dates span `[1e-2,1e2]`;
81 predetermined test dates span approximately `[1e-3,1e3]`; retained dates
are `0` and `0.2`. With 151 memory states the direct solve gives:

| Metric | Before | Proposal |
|---|---:|---:|
| Fit SSE | `4.089e-4` | `1.985e-15` |
| Test SSE | `5.598e-4` | `9.458e-1` |
| Actual retained drift | — | `2.22e-15` |

**The test-quality gate fails and the proposal is not admitted.** The minimum
signed coefficient is `-1.292`. A clock rescaling by `1.7` causes retained
drift `9.89e-4`. Exact fit and retained anchors do not establish unseen-date
quality or semantic generalization.

The initial 33/35 run is preserved as `qualification_v1.json`. Its angle quadrature missed a narrow
endpoint contribution; scaled positive/complement integrals corrected the
oracle. The initial pure proposal lacked independent leakage/update-norm
gates, allowing roundoff-level coordinates to masquerade as usable edit
directions. These gates were added, and earlier runs remain in
`qualification_v2.json` and `qualification_v3.json`. The 37/37 revision-3 run
checked the proposed delta but did not include the rounding in `Theta+Delta`.
Independent review found three finite inputs with actual retained drift of
`1.220703125e-4`, `0.015625`, and `0.125` despite the `1e-10` tolerance. A
fourth control had proposed norm `0.527046277` but actual norm `0.528716385`,
exceeding its `0.528` budget. Revision 4 rejects all four via their intended
materialized-candidate gates and verifies returned diagnostics independently.
The existing repository `AtomicEditor` already has analogous checks; these
were new reference-function defects. The adverse held-out result remains
unchanged after the numerical corrections. `qualification.json` is the fresh
revision-4 execution; historical records do not certify the current source.
