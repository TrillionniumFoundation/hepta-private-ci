# Reproducible bounds and local fixed-H stability diagnostics

This directory makes the numerical evaluations in
[STABILITY.md](../fixed_upper_closed_loop_20261222/STABILITY.md) reproducible
and adds a local diagnostic of the complete frozen discrete closed-loop
model. It performs no data training or model selection.

## Artifacts and provenance

The original workspace ran out of disk space and became unavailable before
its new numerical files were exported. The two source scripts were recovered
from retained text and verified against their original complete SHA256 values.
The numerical computations were then executed anew on the task-owned ROG
recovery checkout. These are explicitly recovery reproductions, not preserved
bytes of the original JSON/NPZ and not additional training.

- [stability_bounds.py](stability_bounds.py): global sufficient inequalities
  at 1,100 decimal digits and a frozen active/FIFO kernel.
- [BOUNDS_RECOVERY.json](BOUNDS_RECOVERY.json): complete high-precision
  constants, matrix inequalities, kernel, Dobrushin values, environment and
  dependency identities.
- [local_stability.py](local_stability.py): stationary-boundary solve, full
  one-step analytic VJP Jacobian, zero-mass projection and finite differences.
- [LOCAL_DIAGNOSTICS_RECOVERY.json](LOCAL_DIAGNOSTICS_RECOVERY.json): all
  eight cases, solver traces, residuals, numerical spectra and work counts.
- [LOCAL_DIAGNOSTICS_RECOVERY.npz](LOCAL_DIAGNOSTICS_RECOVERY.npz): states,
  full Jacobians, bases, analytic/FD projected Jacobians, eigenvalues and
  controller parameters.
- [INDEPENDENT_REVIEW.md](INDEPENDENT_REVIEW.md): read-only mathematical
  review by the independent implementation agent.
- [RECOVERY.md](RECOVERY.md): recovery procedure and interpretation.

Run from the repository root with fresh output names:

    python tools/hcsn/fixed_upper_stability_20261222/stability_bounds.py --out tools/hcsn/fixed_upper_stability_20261222/reproduction/BOUNDS.json
    python tools/hcsn/fixed_upper_stability_20261222/local_stability.py --out tools/hcsn/fixed_upper_stability_20261222/reproduction/LOCAL_DIAGNOSTICS.json

The second command also writes an NPZ. Existing evidence is not overwritten.
Both scripts use the sealed pilot protocol and set the BLAS thread environment
before NumPy import. Versions, platform, initial Git HEAD and actual source
hashes are retained; dependencies are checked again at completion.

The high-precision calculation starts from exact retained binary64 endpoint
and inflated controller-bound values. Its subsequent algebra uses mpmath.
It is not an outward interval enclosure of the scalar inverse or derivative
bounds. Tiny positive constants are strings, not underflowed binary64 zeros.

## 1. Stationarity of the actual finite-step law

At constant actual boundary equal to target, frame velocity is zero.
Let \(Q(b)\) be the active killed generator, \(d(b)\) the B3 deposit and
\(\tau=Mdt\). Define

\[
 z=(-Q)^{-1}d,\qquad j=(\tau+dt+\boldsymbol1^Tz)^{-1},
\]
\[
 a^*=j(z+dt\,d),\qquad q_k^*=dt\,j,\quad 0\le k<M.
\]

These are stationary masses for the actual BE/end-release clock, not the
continuous PDE. The denominator's extra \(dt\) is part of this finite model.

A candidate vector of three boundaries determines all 60 masses and the
controller summaries \(s_i=y_i^Ta_i^*(b_i)\). Solve

\[
 r(b)=t(s(b),u)-b=0
\]

inside the boundary box. The reduced analytic Jacobian follows from

\[
 r_b=t_s\operatorname{diag}(s_i')-I,\qquad
 z'=(-Q)^{-1}(d'+Q_bz),
\]
\[
 j'=-j^2\boldsymbol1^Tz',\qquad
 (a^*)'=j'(z+dt\,d)+j(z'+dt\,d').
\]

The existing controller VJP gives \(t_s\). Bounded least squares uses this
Jacobian. After the reduced solve, the real ClosedLoop forward executes one
full step and its complete state residual is checked. A solver success flag
alone is insufficient. One stationary solution is found per case; global
uniqueness is not asserted.

## 2. Removing only the conserved-mass directions

The three-cell ambient state has dimension \(3(1+16+4)=63\).
Each cell's mass is conserved independently, leaving physical tangent
dimension 60.

Let \(C\) sum the mass coordinates of each cell. Construct the complete
one-step \(J\) with 63 full-network VJPs, and verify \(CJ=C\).
A block-diagonal matrix \(E\) contains each boundary direction plus a Helmert
orthonormal zero-sum basis for that cell's masses:

\[
 E^TE=I,\qquad CE=0,\qquad J_T=E^TJE.
\]

The script checks all three identities and the tangent leakage \(CJE\).
Spectra use \(J_T\). The three ambient eigenvalues near one remain in the
record as conservation evidence, not an instability classification.

### Feasible finite differences

The smallest stationary mass is about \(2\times10^{-11}\). Symmetric
\(10^{-5}\)-scale perturbations in arbitrary orthonormal directions would
make some masses negative.

Choose each cell's largest mass as a removal reference and use
\(e_j-e_{\rm ref}\) for every other mass, together with the boundary
direction. This full-rank physical basis \(T\) admits positive perturbations:
mass is added to a possibly tiny component and removed from the reference.
Use

\[
 DF(x)t\approx
 {4(F(x+ht)-F(x))-(F(x+2ht)-F(x))\over2h}.
\]

Boundary coordinates use central differences within their boxes.
The nominal \(h\) is \(2\times10^{-5}\); the default zero-input case also
uses the predeclared \(10^{-5}\) value. No negative masses, clipping,
renormalization or replacement forward model are used.

Since \(T=ER\), \(R=E^TT\),

\[
 J_{T,FD}=E^T(DF\,T)R^{-1}.
\]

The basis change has condition number \(\sqrt{20}\), not the inverse of a
tiny mass. Every one of the 60 tangent directions is checked.

## 3. Results of the recovery reproduction

The global bound reproduces
\(\log_{10}\epsilon=-775.366246675162607\ldots\) and
\(\log_{10}g_{\rm safe}=-1554.62997367520419\ldots\).
The default controller still fails the conservative global sufficient test.

The local cases use the default controller, nearby constant inputs
\(u=\pm .05(1,1,1,1,1)/\sqrt5\), and the five sealed pilot initial controller
draws at zero input. The unchanged initializer also draws the head in its
prescribed RNG order; the head does not enter these dynamical diagnostics.
No fitted parameters are evaluated here.

| Case | Tangent spectral radius | Maximum scaled VJP/FD difference |
| --- | ---: | ---: |
| Default, zero | 0.9547914429469024 | 2.715e-10 |
| Default, nearby positive | 0.9548001896865845 | 2.751e-10 |
| Default, nearby negative | 0.9547826757068515 | 2.689e-10 |
| Seed 11 initial, zero | 0.9548510192776200 | 3.094e-10 |
| Seed 29 initial, zero | 0.9547453329327815 | 2.638e-10 |
| Seed 47 initial, zero | 0.9548998632675775 | 3.587e-10 |
| Seed 71 initial, zero | 0.9547573120797699 | 2.832e-10 |
| Seed 101 initial, zero | 0.9550487704914213 | 3.194e-10 |

The FD errors match the original retained console summaries; spectral
estimates differ only at roughly \(10^{-14}\) across numerical environments.
The new files retain their own environment and identities.

The default zero-input boundaries are approximately
\((-.50182324,-.51609204,-.57795355)\). Event rates are approximately
\((.62482549,.61356751,.56909902)\) per model-time unit. Every sampled cell
has positive stationary event rate: a stable population regime can coexist
with continuing individual renewal.

### Nonnormality and transients

The default local Jacobian is not a one-step Euclidean contraction:

| Power | \(\|J_T^k\|_2\), rounded |
| ---: | ---: |
| 1 | 1.1518988962 |
| 5 | 1.3168956246 |
| 20 | 1.0642984662 |
| 50 | 0.8745733148 |
| 100 | 0.4559510921 |
| 200 | 0.02678119124 |

Transient amplification is compatible with spectral radius below one.
Eigenvector condition numbers are roughly \(7.3\times10^4\) through
\(4.6\times10^5\); eigenpair residuals and finite matrix-power norms are
therefore retained as well. These are local linear calculations, not
trajectories far from equilibrium.

## 4. Interpretation

For a C1 finite-dimensional map, an exact fixed point with exact tangent
spectral radius below one is locally asymptotically stable on the
conserved-mass manifold. Here the fixed points and Jacobians are numerical,
with cross-checked residuals and derivatives. This is reproducible evidence
for that local regime, not an interval-validated existence or stability proof.

The two nearby input points do not certify an entire input neighborhood.
The calculations do not prove global attraction, arbitrary-input stability,
trained-parameter stability or a uniform continuum-gradient limit.
They do not change the failed global sufficient inequality into a passed
theorem. Finite-horizon BP is separately qualified and does not require
those stronger conclusions.
