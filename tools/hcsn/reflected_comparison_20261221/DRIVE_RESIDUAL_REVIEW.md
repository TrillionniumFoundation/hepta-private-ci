# Independent static review of drive-residual propagation

**Result:** no mathematical or source-correspondence error was found in the
reviewed exact-arithmetic, fixed-grid statement. This review neither evaluates
the new bound on observations nor runs a model, regression, derivative check
or training job. The existing native files were not changed.

## 1. Velocity sensitivity, including both endpoints

In `hcsn_qvi::law_step`, let the mesh width be `h` and the time step `dt`.
The right and left rates are

\[
a_+(v)=D/h^2+(\mu-v)/(2h),\qquad
a_-(v)=D/h^2-(\mu-v)/(2h).
\]

Their derivatives are `-1/(2h)` and `+1/(2h)`. An interior active column has
two opposite off-diagonal derivatives of magnitude `dt/(2h)` and zero
diagonal derivative. Its absolute derivative-column sum is therefore `dt/h`.

At the bottom column, the lower kill coefficient is velocity-independent.
The remaining right transfer has derivative `-dt/(2h)` and the diagonal has
derivative `+dt/(2h)`. The same sum `dt/h` holds. At the top, the reflected
wrapper returns the velocity-independent kill mass to the last active bin,
so the final diagonal is `1 - dt * a_minus`. Its derivative and the left
transfer derivative again have total absolute magnitude `dt/h`.

Thus `c_v = dt/h` has neither a missing factor of two nor an unaccounted
endpoint term. The age shifts have zero velocity derivative. Nonnegative
rates and stays on the stated admissible domain make the reflected matrix
column-stochastic, and its induced L1 norm is one.

## 2. Reset deposition and the maximum-column estimate

The four cubic B-spline weights in `deposit` have derivatives, in their
fractional coordinate `u`,

\[
-\tfrac12(1-u)^2,\quad \tfrac32u^2-2u,\quad
-\tfrac32u^2+u+\tfrac12,\quad \tfrac12u^2.
\]

On `[0,1]` the first two are nonpositive and the last two nonnegative. Their
absolute sum is `1 + 2u - 2u^2`, with maximum `3/2`. Since
`du/db = -1/h`, this proves `c_b = 3/(2h)`. The embedded spline vector is C2
at stencil joins; integrating its L1 derivative gives the global bound even
when two boundaries use different stencils. The normalization denominator is
identically one in real arithmetic.

For the actual boundary box, the reset gap is `[.25,.65]`, while the mesh
coordinate `gap/h - .5` is `[4.5,12.5]`. The four-bin stencils are contained
strictly inside the 40 active bins. No truncation or boundary renormalization
invalidates the constant.

Active columns depend on `v` but not the reset boundary; only age column zero
depends on the new boundary through release deposition. Other age columns
are deterministic shifts. Consequently no single column carries both
perturbations, giving the valid estimate

\[
\|(T-T^*)p^*\|_1
\le\max\{c_v|v-v^*|,c_b|b'-b'^*|\}.
\]

The coefficients multiply the unit probability mass of a **single cell**.
There is no factor of 40, 48 or four upper cells to insert. The note applies
the one-cell argument separately and combines the resulting feature bounds.

## 3. Fields and coupling

For the exact reflected Call field, `0 <= C'(y) <= Q/r`; hence the active
weights lie in `[0,1]`. Differentiating each age weight gives

\[
\gamma'_j(b)=\big[-(1-w_j)Q/r-w_j C'(R-b)\big]/C(L),
\]

which is nonpositive with absolute value at most `Q/(r C(L))`. This proves
both the endpoint maximum for `F_C` and the boundary constant `L_C`.

For Risk, write `D_b = 1 - delta * psi(R-b) >= m`. Its active amplitude
derivative has magnitude `m delta |psi'| / D_b^2`; the derivative magnitude
of the release quantity `a * psi(R-b)` is `m |psi'| / D_b^2`. Thus
`L_P = 2 H_1/m` bounds both, including age discount factors. Using L1 probability
distance and unit mass proves the stated observation inequalities.

The network reads the old state for every controller. Its lower cells have
no upper input, and all their parameters and all initial-boundary parameters
are frozen. Thus lower messages and initial laws coincide. Candidate bias
and cross-input terms cancel in the state-difference calculation; the
candidate's departure from the forced inverse drive remains in the explicitly
defined residual. It is essential, as the note states, to use the actually
installed coefficients after cap, signed probe and gain encoding.

## 4. Matrix factors and readout indexing

Substituting the separate velocity bound and the next-boundary bound into the
sum version of the population inequality gives exactly

\[
M_{21}=c_v a_v+c_b\alpha,\quad
M_{22}=1+c_v g_v+c_b\lambda,\quad
q_2=c_v e_v+c_b\eta.
\]

For `dt=.0125`, `h=.05`, `rho=1.5`, and `S=.4`, the constants simplify to

\[
c_v=\tfrac14,\quad c_b=30,\qquad
M=\begin{pmatrix}
\frac{157}{160}+\frac{3A}{1600}&\frac{3G}{1600}\\
\frac{477}{16}+\frac{3A}{32}&1+\frac{3G}{32}
\end{pmatrix},\qquad
q=\begin{pmatrix}\frac{3}{1600}\\\frac{3}{32}\end{pmatrix}.
\]

These are exact substitutions into the theorem, not numerical experiments.
All entries are nonnegative, so induction proves the matrix-power bound.
Clipping an upper estimate at the known distances `S` and 2 remains valid
because both trajectories stay in the boundary box/probability simplex.
It supplies no contraction or small-error result by itself.

The source accumulates **post-step** upper boundaries and reads the final
post-step state. Thus the mean feature sums indices `1..T`, and the factors
`2/(S T)` and `2/S` in the note are correct. Zero residual with identical
initial states implies identical trajectories by direct induction, independent
of whether the conservative matrix bound is numerically useful.

## 5. Scope of future numerical extensions

The proof is for exact analytic fields and real arithmetic. The finite native
Taylor branch and ordinary floating-point operations have not become exact
through this review. If a future calculation introduces separate local
boundary, velocity and population defects `eps_b`, `eps_v`, and `eps_p`,
substitution must also propagate the first two into the population bound:

\[
\text{additive vector}=
(\epsilon_b,\ c_v\epsilon_v+c_b\epsilon_b+\epsilon_p)^T,
\]

unless the definition of `eps_p` already includes those effects. This is an
explicit interpretation of the note's final conditional-error paragraph;
no such numerical enclosures are asserted for the saved experiment.

## Reviewed identities

| File | SHA256 |
| --- | --- |
| `DRIVE_RESIDUAL_PROPAGATION.md` | `0166c5ce1215fed5d6186ebd85389fec22b0af331d112bc344f6f8f0c9ff680c` |
| `codex-rs/hepta-neuron/src/hcsn_qvi.rs` | `dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28` |
| `reflected_boundary_20261221/reflected_ops.rs` | `8359cf5ee4edd65c6a9a2a56dfe85be061be1f75a1f47c2d2737f29f5e91f9cc` |
| `reflected_network_20261221/network.rs` | `249e799bd92716d00b1717f381a1773a24f57e8a137894bb54f991a8acbf4d93` |
| `reflected_comparison_20261221/direct.rs` | `091bd113cd087a0b788e1bcc3713f202f7f8431a8c88b0606306f3705ec72be0` |
