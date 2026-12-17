# Direct identification of a declared first-passage cell

This experiment identifies drift and diffusion parameters of a specific Brownian
cell. Its observable is a first-passage Laplace transform; a text answer alone
does not provide that observable. The result does not recover a generic LLM.

## Model and direct inverse

During one passage, let

\[
dX_t=\mu_i\,dt+\sqrt{s}\,dW_t,\qquad \mu_i=\phi_i^\top\beta,\quad s>0.
\]

The upper threshold has known distance \(d_i>0\). For known \(\lambda_i>0\),

\[
q_i=\mathbb E[e^{-\lambda_i\tau_i}\mathbf1_{\tau_i<\infty}]
=\exp\left[-d_i\frac{\sqrt{\mu_i^2+2\lambda_i s}-\mu_i}{s}\right].
\]

Set \(a_i=-\log(q_i)/d_i\). The exact inverse is

\[
[\phi_i^\top,a_i/2]\begin{bmatrix}\beta\\s\end{bmatrix}=\lambda_i/a_i.
\]

Full column rank gives unique identification in this parameter family, provided
the recovered variance is positive. The positive-root equation rules out
spurious solutions from squaring. Single-context, single-discount observations
at many distances still leave drift and variance confounded. Two discounts at
the same context remove that confounding; an unknown distance scale preserves
the transformation \((d,\mu,\sigma)\mapsto c(d,\mu,\sigma)\).

## Dual direction and renewal cases

For two truly opposite one-sided transforms at the same discount,

\[
s=2\lambda/(a_+a_-),\qquad
\mu=\lambda(1/a_+-1/a_-).
\]

These are not the transforms of a process stopped at whichever of two boundaries
is first reached. Two payoff functions of the same hazard do not supply this
extra direction.

For immediate hit reward \(R>0\), a fixed reset state, and a known refractory
delay, let \(D=e^{-\lambda\tau_{ref}}\), and let \(V_r\) refer to the active reset
state after the delay has ended. With no running reward,

\[
V_r=q_r(R+DV_r),\quad q_r=V_r/(R+DV_r),\quad q_x=V_x/(R+DV_r).
\]

Known renewal semantics therefore permit inversion to the same \(q\). They add
no independent identification rank. Unknown reset parameters are not solved.

## Bounded noisy observations

Noise in \(q\) affects both the inverse design matrix and its response.
Unweighted transformed least squares is not automatically unbiased. For a
calibrated interval \([q_L,q_U]\), define \(a_L=-\log(q_U)/d\) and
\(a_U=-\log(q_L)/d\). The observation is exactly equivalent to

\[
a_L\phi^\top\beta+\tfrac12a_L^2s\le\lambda,\qquad
a_U\phi^\top\beta+\tfrac12a_U^2s\ge\lambda.
\]

The quadratic has one positive root and is negative before that root and positive
after it. Thus these constraints form a convex polyhedron. A floating-point LP
estimates coordinate bounds and detects the tested inconsistency; it is not a
rigorous outward interval enclosure. The numerical experiment explicitly adds
the physical-domain assumption \(s\ge10^{-6}\). Solver failure remains unknown,
not mathematical infeasibility. Bounds at 0 and 1 can be uninformative.

## Reproduction and evidence

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python analytic_boundary_inverse.py --seeds 20 --output analytic_boundary_results.json
```

The script includes:

- Three complementary logical clients with ranks 3, 3, 3 and aggregate rank 5.
- Single-discount and unknown-scale counterexamples.
- Independent finite-difference backward-generator solves and grid refinement.
- Direct inverse-Gaussian samples of first-passage times, rather than time-stepped
  SDE simulation, at 2,000, 20,000 and 200,000 draws.
- Additive measurement noise and near-boundary ill-conditioning. The nonlinear
  least-squares baseline uses all observations and finite-difference derivatives;
  its full forward-call count and wall time are recorded.
- An interaction hidden from all axis-only clients, exposed by actual joint
  samples. More clients carrying the same missing information do not reveal it.
- Opposite one-sided channels, known renewal inversion, and interval feasibility.

Noiseless distributed parameter relative error is at most 5.20e-15 across 20
seeds. Generator mesh halving reduces inverse parameter error approximately four
fold. First-passage sampling gives mean relative errors 2.49%, 0.943%, 0.250% at
the three sample counts. These are within-model diagnostics, not task accuracy.

Near a threshold, additive q noise of 1e-4 produces mean direct-inverse parameter
relative error about 60.9%; ordinary-distance error at that noise is about 0.0207%.
The same direct identity is therefore useful only with informative observations
and appropriate uncertainty checks.

Computing q from current parameters and inverting it is only a consistency check.
Learning requires independent observations or externally defined desired q values.
The experiments do not supply hidden cell targets from final language outputs,
train a representation, prove a generally closed parameter field, or integrate
candidate adoption into a live runtime.
