# Independent review of temporal gradient refinement

Reviewer: /root/temporal_theory. Read-only review of executed source,
report, and README; no numerical rerun.

| Artifact | SHA256 |
|---|---|
| refine.py | d58ced3ba6bf40cf6009b06962f64d29b3ca7eaf6003363ed1dac67c26960597 |
| REFINEMENT.json | 95ac32f5802d79ed8151f9be960c70caa362e53400a861244c2913d84916846a |
| README.md at review | 710229e258469959e92a950b901d9f35d4029e057c8750ff3a8eba8a01dd54e6 |

The JSON script identity equals the inspected source. Dependency hashes
agree with the previously qualified scalar/temporal files. The source fixes
all five configurations, four parameters, two FD levels, and FD step
before execution.

## Common objective and clocks

Physical horizon \(T=0.8\) and refractory duration \(\tau=0.1\) remain
fixed. FIFO bins double from 4 to 64 while timestep halves. Input is
sampled at step start; observation weights use the post-step time and
include \(dt\), exactly as declared.

An event value is the absorbed probability during a step. The term
\(0.13\sum_k e_k\) therefore needs no additional \(dt\). Terminal FIFO
weights use physical remaining age \(dt(j+1)\).

The terminal spatial functional is \(0.31y^2\), not physical \(0.31x^2\).
In physical coordinates it means

\[
 0.31\int_b^H[(x-b)/(H-b)]^2\rho(x,T)\,dx.
\]

It is the same stated geometric functional across grids. At fixed ALE
mass coordinates its weights are fixed, so no separate terminal boundary
derivative is missing beyond the explicit \(0.2b(T)\). A different
physical-coordinate functional would require a different chain rule.

## Complete parameter chain

Let \(d(b)\) be the B3 deposit at the fixed physical reset location.
The initialization is \(q_0=d(\beta(\theta_0))\), with empty FIFO. The
implementation includes

\[
 J_{\theta_0}
   =[\bar b_0+\bar q_0^\top d_b(b_0)]\beta'(\theta_0).
\]

Thus the initial cost affects both boundary and grid representation of
the same physical reset location.

Each post-step observation cotangent is added before calling the temporal
pullback. The event seed is 0.13. The resulting target-boundary cotangent
is multiplied by
\(\beta'(K_k)[1,\sin(2\pi t_k/T),\cos(2\pi t_k/T)]\).
Old-state cotangents then continue backward. No missing initialization,
shape, terminal, event, or forcing-basis term was found.

Central differences recompute the complete forward objective at perturbed
parameters. They do not use the VJP to construct their reference.

## Evidence and limits

The retained maximum scaled FD error is \(2.805\times10^{-11}\).
Adjacent gradient-vector differences are
\(0.0455637,0.0230263,0.00886127,0.00342727\), decreasing along this
prescribed path. All five levels are kept. Counts are consistent:
992 base forward/reverse steps, plus eight perturbed forwards at 32 and
256 steps, give 3296 forward and 992 adjoint solves.

The table does not prove a continuum gradient limit or separate spatial
and temporal orders. Mesh, timestep, B3 initialization/reinjection width,
FIFO clock bias, and quadrature change together. Initial data approach a
physical Dirac mass, adding a regularity issue to a differentiated
convergence theorem. No uniform trained-parameter bound follows.

The README correctly notes that a 16-bin derivative can pass a discrete
FD check while materially differing from the finer-grid derivative. The
numerical-consistency conclusion is supported with these limits.

No frozen source was edited, no FD experiment was repeated, and no
real-data training occurred in this review. The report contains NPZ
identities; this mathematical review does not claim a separate binary
artifact audit.
