# Complete renewal response: analytic law versus the numerical population

This additional check addresses a specific gap left by the original validation:
the killed-heat reference stops before the first reset. The present comparison
retains every activity cell and every deterministic-age bin, excites the moving
boundary, and compares the resulting **full renewal susceptibility** with its
independent analytic expression. Original `VALIDATION.json`, the training
protocol and the 30-update training result remain unchanged.

The result is numerical consistency at specified points and refinements. It
does not establish uniform spectral convergence, continuum gradient convergence,
nonlinear PDE well-posedness, or stability of arbitrary coupled networks.

## 1. Analytic reference and time alignment

For fixed `D,L,a,d,b`, let `Z=L-b`, `A=L-a` and

\[
 J_*=[d+(Z^2-A^2)/(2D)]^{-1},\quad k=\sqrt{s/D}.
\]

The zero-drift physical moving-boundary susceptibility is

\[
 \chi(s)=\frac{J_* k\tanh(kZ)}
 {1-e^{-sd}\cosh(kA)/\cosh(kZ)}.
\]

The derivation and analytic scope are in
`../regenerative/TRANSIENT_THEORY.md`. It includes boundary shape, fixed
absolute reset, and deterministic delay. It is not the derivative of the
stationary rate substituted as an instantaneous dynamic law.

The compared numerical output is the old-state instantaneous flux used by the
controller, `J_n=lambda(b_n)*active[n,0]`. Its derivative includes
`lambda_b*active[n,0]` as well as the first-cell mass derivative. Interval
emission `E_n/dt` is a different quantity in this midpoint-coefficient scheme
and is **not** used as an uncorrected proxy.

Feedback matrices are zero in this test. The external controller forcing is
chosen at the derivative level to prescribe a unit physical boundary
perturbation. Thus the measured ratio is `delta J/delta b`, not the closed-loop
input-to-output response of the guard controller.

## 2. Complete discrete resolvent

At a numerical stationary population, let `F` be the analytic JVP matrix on
**all activity and refractory-age masses** when the boundary perturbation is
zero. Two separately calibrated shape inputs prescribe
`(delta b_n,delta b_(n+1))=(1,0)` and `(0,1)`, giving vectors `g_old,g_new`.
For `z=exp(i*omega*dt)`, the complete response obeys

\[
 (zI-F)c=g_{\rm old}+zg_{\rm new}.
\]

The calibration is verified in physical `b`, including the derivative of the
guard coordinate. No finite difference supplies these matrices or inputs; they
come from the analytic discrete JVP already checked against finite differences.
The comparison target is the independent continuum closed form.

`F` retains the probability mass eigenvalue 1. Every tested frequency is
nonzero, with `z != 1`; that mode is not mistaken for an instability or removed
through an arbitrary normalization. The response is independently checked to
have zero total probability tangent, and all linear solves have recorded
residuals.

## 3. First general-point check

`verify_renewal_response.py` records `RENEWAL_RESPONSE.json` at
`D=.7,L=1,a=.6,d=.4,b=0`, using 16/32/64/128 activity cells and 10/20/40/80
age bins, with the physical delay held fixed. At frequencies `.3,1.2,3.0`,
the finest relative errors are respectively `0.00987%`, `0.07806%`, and
`0.42042%`. All refinements decrease the error. This check established full
reset/age/shape consistency at a simple reference point; it was then extended
to the original two outer branches.

## 4. Outer branches expose a real resolution limitation

`verify_branch_response.py` records the original branch check in
`BRANCH_RESPONSE.json`. Its constants are
`D=1,L=1,a=.9,d=1.755`, with `b=-1` and `b=.5`. It tests frequencies
`.3,1.71,3.35,6.0` at 32/64/128/256 activity cells and 39/78/156/312 age bins.
The time step decreases from `.045` to `.005625` at fixed physical delay.

Every frequency's error decreases. However, the finest of these first four
grids is still insufficient for one-percent accuracy on the high branch:

| Boundary | Frequency | Relative error at `N=256,M=312` | Magnitude of continuum renewal denominator |
| --- | ---: | ---: | ---: |
| `-1` | `.3` | `0.04362%` | `.988715` |
| `-1` | `1.71` | `0.53348%` | `1.005894` |
| `-1` | `3.35` | `0.50929%` | `1.091904` |
| `-1` | `6.0` | `0.66631%` | `.991107` |
| `.5` | `.3` | `1.09084%` | `.554975` |
| `.5` | `1.71` | `4.48385%` | `1.984144` |
| `.5` | `3.35` | **`6.11971%`** | **`.0555080`** |
| `.5` | `6.0` | `5.17947%` | `1.183333` |

The high-branch denominator at `omega=3.35` is small. Delay and numerical time
discretization error therefore matter materially. The first branch result is
preserved with its absolute errors, relative errors, complex responses and
denominator magnitudes; it is not hidden behind a general “validation passed”
label. The numeric-integrity gates in that file are not a one-percent accuracy
claim.

## 5. Exact discrete age elimination makes finer verification economical

The finer comparison uses the **same full discrete linearized model**. It
eliminates the age recurrence algebraically in the frequency domain, then
reconstructs every age bin and checks the answer against the original full
JVP. This is an exact linear algebra transformation of the finite-grid model,
not a finite-dimensional time-domain closure of the continuum population.

Let `K=I-dt*A` be the frozen implicit activity matrix, `rho` the normalized
reset vector, `alpha=dt*lambda`, and let the combined shape vector be
`g=g_old+z*g_new`. Write its activity part as `gamma`, its first age entry as
`eta`, and set `zeta=eta-alpha*gamma[0]`. Other shape-age entries are zero.
If the unknown activity response is `v` and the age response is `r_k`, then

\[
 r_0=\alpha v_0+\zeta/z,\qquad r_k=r_0z^{-k}.
\]

Consequently,

\[
 \left(zK-I-\rho\alpha z^{-(M-1)}e_0^\top\right)v
 =K\gamma+\rho\zeta z^{-M}.
\]

This is a tridiagonal matrix with one rank-one correction. Define

\[
 T=zK-I,\quad
 w=T^{-1}(K\gamma+\rho\zeta z^{-M}),\quad
 v_* =T^{-1}(\rho\alpha z^{-(M-1)}).
\]

Then

\[
 v=w+v_*\frac{w_0}{1-v_{*,0}}.
\]

Two tridiagonal right-hand sides and one scalar correction determine the
response. The complete age vector is reconstructed using its `M` powers of
`z`. The exact discrete delay phase remains present. The scalar correction's
denominator is recorded, rather than assumed safely bounded away from zero.

`verify_refined_response.py` first matches this result against the original
full dense solve at `N=256,M=312`. The maximum susceptibility difference is
`4.10e-10`. At every finer point, an independent evaluation of the original
full JVP verifies `(zI-F)c-g`; zero probability tangent is checked again.
The method reduces the **verification solve's** work and storage. It does not
make nonlinear time-domain rollout or training independent of its state size.

## 6. Further refinement and measured accuracy

`REFINED_RESPONSE.json` preserves the further grids
`(N,M)=(256,312),(512,624),(1024,1248),(2048,2496)`, maintaining physical delay
`1.755`. At the final `dt=.000703125`:

| Boundary | Frequency | Relative error at `N=2048,M=2496` | Final refinement order |
| --- | ---: | ---: | ---: |
| `-1` | `.3` | `0.00546%` | `.99973` |
| `-1` | `1.71` | `0.06685%` | `.99950` |
| `-1` | `3.35` | `0.06324%` | `1.00137` |
| `-1` | `6.0` | `0.08259%` | `1.00175` |
| `.5` | `.3` | `0.13644%` | `.99987` |
| `.5` | `1.71` | `0.56096%` | `.99983` |
| `.5` | `3.35` | **`0.80692%`** | `.98874` |
| `.5` | `6.0` | `0.65110%` | `.99885` |

All eight points now have less than one-percent relative error, and every
additional refinement reduces the error. This is consistent with first-order
time convergence. The near-resonant high-branch error has not disappeared by
definition or normalization; it decreased under actual refinement.

This particular refinement path uses 4,544 probability coordinates per
population at the finest level, plus the boundary coordinate, and roughly
1,422 time steps per model-time unit. Those numbers are sufficient for the
reported sampled accuracy on this path, not proven minimum requirements.
They make clear why a verified population model alone does not establish
a computational advantage for large encoders. Optimized simulation,
controlled approximations, or a different accuracy target require separate
design and evidence.

## 7. Independent source review

The independent theory reviewer inspected the ALE equations and the critical
forward/JVP/VJP formulas. They confirmed the Jacobian, ALE velocity sign,
absorbing flux conversion, fixed physical-reset derivative, SG rate
derivatives, implicit adjoint and old-flux controller chain. They also noted
that the half-cell absorbing coefficient is a diffusion boundary fit, not a
complete finite-Peclet SG boundary fit. It is consistent for fixed smooth
boundary velocities; no arbitrary-step accuracy claim is made. This review
was separate from the implementation's own numerical checks and did not
modify the frozen code.

## 8. Reproduction

Dependencies remain Python, NumPy and SciPy:

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python verify_renewal_response.py --output RENEWAL_RESPONSE_REPLAY.json
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python verify_branch_response.py --output BRANCH_RESPONSE_REPLAY.json
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python verify_refined_response.py --output REFINED_RESPONSE_REPLAY.json
```

The refinement script intentionally reads the frozen `BRANCH_RESPONSE.json`
for its independent dense reference and records that file's hash. It does not
overwrite any original result. All three result files identify the exact
source files used in their respective executions.
