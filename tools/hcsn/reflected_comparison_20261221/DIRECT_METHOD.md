# Reflected inverse-force direction under the common comparison shell

This is a new implementation of the documented reachable inverse-force idea,
using the frozen **reflected** network's phase observations and population law.
It is not an execution result. Its API, gain floor, initializer, training order,
common search and evaluation endpoint are fixed in `EXECUTION_PROTOCOL.json`
and `API.md`. No body JVP or VJP is called by `direct.rs` or its two private
modules. The analytic output CE error is used explicitly.

## 1. Coordinates, current anchor and solver

Each upper cell has effective coefficients

\[
c=(c_0,c_s,c_{\ell0},c_{\ell1},c_{\ell2},c_{\ell3},g_C,g_R),
\quad g_C,g_R\ge10^{-8}.
\]

This is the same absolute lower bound as the driver's candidate legality and
initialization checks. The direct API verifies that its supplied current
coefficients equal those extracted from the supplied network. It changes no
raw parameter itself. The other 134 coordinates, including the entire head,
are controlled and frozen by the common driver.

For forced pre-step states, a row is
\(X=(1,s,s_{\ell0},\ldots,s_{\ell3},-C,+R)\).
The signs belong to this row: both effective gains remain positive.
For each upper cell, with \(m=32\cdot80\) rows, define
\(S_{jj}=\max(\sqrt{(X^TX)_{jj}/m},10^{-8})\), except \(S_{00}=1\).
There is no column centering. Write \(Z=XS^{-1}\), \(\gamma=Sc\).
The fit minimizes

\[
\|Z\gamma-y\|^2/m+\|\gamma-Sc_{\rm current}\|^2,
\qquad \gamma_6\ge S_{66}10^{-8},\quad
\gamma_7\ge S_{77}10^{-8}.
\]

Thus \(H=Z^TZ/m+I\) and \(q=Z^Ty/m+Sc_{\rm current}\).
The native solver enumerates all four active sets, fixes active gain equalities,
solves the remaining SPD system by Cholesky, and checks primal feasibility,
free stationarity and nonnegative active components of \(H\gamma-q\).
The numerical KKT tolerance is \(10^{-8}(1+\|q\|_\infty)\).
All cases are saved, including rejected or failed solves. Selecting the least
objective KKT-valid case uses the fixed mask order to break an exact tie.
The solver does not clip an unconstrained gain to make it feasible.

In exact arithmetic, when the feature target is zero, the forced trajectory
equals the current free trajectory and \(y=Xc_{\rm current}\). Because the
current anchor is feasible, the strictly convex objective has its unique zero
at that anchor. This removes the old historical-anchor pullback bias. It does
not imply a descent guarantee for a nonzero target or exact zero edits in the
presence of floating-point inverse-drive and moment accumulation errors.

## 2. Fixed-head descent and endpoints

For fixed \(W\in\mathbb R^{8\times10}\), current logits \(l\), and true label
\(y\), solve once per example

\[
(WW^T+I)d=W(e_y-\operatorname{softmax}(l)).
\]

The native code reuses one 8-by-8 head Cholesky factor per batch and does not
recenter the computed output error. A uniform factor
\(a=\min(1,.02/\|d\|_\infty)\) caps the entire eight-vector; for zero direction
take \(a=1\). There is no coordinatewise target clipping.

With \(u_n=n/80\), \(n=1,\ldots,80\), let

\[
\phi_n=\frac{u_n(1-u_n)}{\overline{u(1-u)}},\qquad
\psi_n=u_n-\bar u\phi_n.
\]

Then \(\bar\phi=1,\phi_{80}=0,\bar\psi=0,\psi_{80}=1\).
The initial displacement is explicitly zero. A target feature vector
\(\Delta=(\Delta_{\rm mean},\Delta_{\rm final})\) therefore has physical
boundary displacement \(z_n=\mathrm{SPAN}(\Delta_{\rm mean}\phi_n+
\Delta_{\rm final}\psi_n)/2\), with precisely the requested post-step mean
and final normalized-boundary features in exact arithmetic.

## 3. One common reachable factor

On the cached current free trace, define

\[
q_n^0=\frac{b_{n-1}+v_n/\rho-\mathrm{LOW}}{\mathrm{SPAN}},\qquad
\Delta q_n=\frac{z_{n-1}+(z_n-z_{n-1})/(\rho\,dt)}{\mathrm{SPAN}}.
\]

All 320 original upper-cell arguments must be strictly in \((0,1)\).
Take \(B\) as the minimum positive endpoint-slack ratio over all these rows
and set \(\beta=\min(1,B/2)\); if every displacement is zero, take \(\beta=1\).
The same \(\beta\) multiplies all eight features. For every row,

\[
q_n^*=q_n^0+\beta\Delta q_n\ge q_n^0/2>0,\qquad
1-q_n^*\ge(1-q_n^0)/2>0.
\]

The controller update is a convex combination because \(\rho dt=.01875\).
It consequently preserves the boundary interval and the speed bound
\(|v|\le\rho\,\mathrm{SPAN}=.6\) in exact arithmetic. The implementation
also replays the actual scalar arithmetic and then independently checks the
forced population-law rollout. Saturated original arguments and any failed
strict numerical gate are rejected; there is no fallback beta search or
positive beta floor. Underflow-to-zero is saved, not hidden.

For \(\alpha=a\beta\in[0,1]\), the fixed-head CE Hessian is bounded by
\(WW^T/2\). With exact solve this gives

\[
L(f+\alpha d)-L(f)
\le-\alpha\{(1-\alpha/4)\|W^Td\|^2+\|d\|^2\}\le0.
\]

For solve residual \(e=(WW^T+I)d-W(e_y-p)\), add \(\alpha e^Td\) to this
bound. Saved diagnostics include the residual, actual affine target CE and
the rounding discrepancy between the adjusted target and \(\alpha d\).
The displayed residual-corrected expression concerns the ideal displacement
\(\alpha d\); it does not enclose every floating-point operation or the
additional target-association roundoff.

## 4. Forced law, free proposals and failure scope

The lower four velocities come from the unchanged cached free trace. Since
their parameters, initial state and inputs are unchanged, their laws remain
identical; the implementation explicitly checks the entire lower state after
every reflected step. Upper observations use the **current forced pre-step**
probability law and the frozen reflected fields. The target drive is
\(\log q-\log(1-q)\). `reflected_law_step` supplies reflection, FIFO and reset
in the new boundary frame. Mean/final feature reproduction is separately
checked at tolerance \(10^{-12}\), as is lower-state equality.

The returned direction is only \(D=c_{\rm fitted}-c_{\rm current}\).
The driver applies the shared .01 direction cap and eight signed probes to
both search arms. Neither ridge optimality, reachable target CE descent nor
forced feature reproduction proves that a free rollout improves. Only the
common free-batch CE/correctness rule accepts a candidate. In particular,
negative coefficient probes are not justified by the positive target bound.

Expected strict-q/domain/velocity infeasibility and numerical head/SPD/KKT
failure yield an unusable proposal. API violations, initial-state or reflected
phase/law errors, lower/feature mismatches and collocation-count inconsistency
are invariant failures: partial records are written and the driver receives
an error, aborting the scientific arm. I/O errors also propagate.

`TARGETS.json`, `COLLOCATION.json`, `REGRESSION.json` and `DIRECT_SUMMARY.json`
retain target/forced diagnostics, raw accumulated Gram/rhs/y-square moments,
current anchors, every active set and partial work on failure. Normal complete
work consists of 1 initial-state construction, 1 head factorization with 32
right-hand sides, 10,240 constraint rows and 10,240 scalar replay rows, 2,560
forced law steps, 10,240 forced phase calls, and 16 regression factorizations
and right-hand sides. Head-only softmax/affine/CE operations are counted too.
The driver's 32 existing task forwards are identified as received, never
counted again as new forwards. Zero body reverse calls does not mean zero
training work. Timers include diagnostic serialization; nested times are not
added again to the driver's whole-arm time.

Before first execution, an evidence-only extension also saves `Q_ROWS.f64le`
and `COLLOCATION_ROWS.f64le`, described by `EVIDENCE_ROWS.json`. Both have no
binary header and use little-endian IEEE754 binary64. Their row order is
example, then time, then upper cell 4 through 7. A q row stores the actual
`q0,delta_q` used to construct the bound. A collocation row stores the exact
eight design values followed by its inverse-sigmoid drive. A complete round
has 10,240 rows in each file. An interrupted or controlled-failure round has
the recorded prefix, not padded zeros: a q constraint that fails its validity
gate is counted as attempted but is not a retained finite q row; a design row
generated before a later failed law step remains retained and in the moments.
Binary-write time is separately reported and is included in the enclosing
direction timer. These files allow an independent saved-data reconstruction
of the full minimum bound, Gram, rhs and y-square; they do not independently
establish that the design observations came from a correct population state.

Source lineage: `../reachable_inverse_20261221/METHOD.md`, the old
`../inverse_force_20261221/force_solver.py`, and
`../reflected_network_20261221/{METHOD.md,TRAINABILITY.md,COMPARISON_SCOPE.md}`.
This port is an adaptive follow-up to prior exposed results, not a first
discovery of reachable inverse-force editing or an independent benchmark.
