# Known-source operator inverse: inhomogeneous financial fields

## Scope and interface

`known_source_compiler.py` closes one specific algebraic gap in the homogeneous
discounted-hit compiler. It inverts two **complete state fields with independently
supplied running sources** satisfying

\[
 Q f^{(k)}=q_k f^{(k)}-s^{(k)}.
\]

It does not obtain those fields or sources from raw observations. It does not
change `generator_compiler.py`, prove membership in the original HCSN force
family, or train a multimodal network. Both the financial PDE and this inverse
require a source with the correct sign and units.

`KnownSourceProbe(discount, boundary, values, source, topology, field_unit,
time_unit, field_scale)` carries the complete field, including two endpoint
slots, and an `n`-element running-source vector. Values and sources may be
signed. `forward_probe` constructs a teacher field by a dense resolvent solve.
`compile_known_sources(first, second)` returns an immutable positive-rate
`BirthDeath` model and numerical diagnostics, after independent banded forward
verification. A reflecting upper endpoint uses an unreachable canonical zero
sentinel, with the final active site's right rate exactly zero.

`field_scale` is a declared positive quantity with the same units as its field.
Each complete equation is divided by that scale before conditioning checks.
The source has **field units per declared time unit**, and the discount and
rates have inverse-time units. The two probes can use different field units,
but their time unit must agree. Unit labels are contracts, not automatic unit
inference. Multiplying a field, its boundary, its source and its declared scale
by the same factor leaves the inverse unchanged. Changing seconds to
milliseconds requires dividing discounts and sources by 1000, and divides
the recovered rates by 1000. The tests cover both transformations.

## Finite-chain inverse and uniqueness

Let active sites be `1,...,n` and let `0` be an absorbing endpoint. For two
absorbing endpoints, `n+1` is also absorbing. With a reflecting upper endpoint,
site `n` has a left transition only. For every uncapped active row define

\[
 M_i=\begin{pmatrix}
 f^{(1)}_{i-1}-f^{(1)}_i&f^{(1)}_{i+1}-f^{(1)}_i\\
 f^{(2)}_{i-1}-f^{(2)}_i&f^{(2)}_{i+1}-f^{(2)}_i
 \end{pmatrix},\quad
 y_i=\begin{pmatrix}q_1f^{(1)}_i-s^{(1)}_i\\
 q_2f^{(2)}_i-s^{(2)}_i\end{pmatrix}.
\]

If `M_i` is invertible, the only possible rates are

\[
 (\ell_i,r_i)^\mathsf T=M_i^{-1}y_i.
\]

**Conditional realization theorem.** Suppose every uncapped matrix is
invertible, all inferred physical rates are strictly positive, and the
reflecting cap, if present, has one positive left rate satisfying both
equations. Then this generator uniquely realizes both supplied fields as
discounted Dirichlet solutions with their supplied running sources and
endpoint values, for `q_k >= 0`.

Proof: local inversion makes each row equation hold. Strictly positive left
rates on a finite connected chain give an absorbing path from every site.
The killed subgenerator `Q_AA` is therefore transient. For every `q >= 0`,
`qI-Q_AA` is a nonsingular M-matrix; equivalently,

\[
 (qI-Q_{AA})^{-1}=\int_0^\infty e^{-qt}e^{tQ_{AA}}\,dt.
\]

It has a unique solution for the supplied source plus boundary injection.
Thus the fields recovered by that global solve are the supplied fields.
Any other generator in this same row-local birth-death class satisfying the
two fields has the same locally unique rates. At the reflecting cap only
one rate is unknown: solve from the better-resolved left contrast, then
check the other equation. The unused sentinel is not a second physical exit.
Its column is excluded from the cap equation's residual scale, so a large
common field offset cannot conceal incompatible running sources.

The implementation rejects nonfinite data, unresolved declared-scale
contrasts, excessive condition number, nonpositive physical rates, violated
rate budgets, inconsistent cap equations, and a failed independent forward
check. It does not clip rates or silently alter the targets. The initial
teacher uses a dense assembly and `numpy.linalg.solve`; verification builds
the three tridiagonal bands separately and uses `scipy.linalg.solve_banded`.
This establishes consistency for the finite-chain model, not a continuum
convergence theorem.

### Zero discount and source identifiability

The homogeneous `q_1=q_2=0, s_1=s_2=0` problem cannot identify the clock:
positive rescaling of all rates preserves harmonic fields. The nonzero
known-source problem is different. If `q_1=q_2=0` but the supplied sources
make `M_i` invertible, `M_i rates=-s_i` fixes the absolute clock. It would be
incorrect to copy a blanket all-zero-discount rejection into this module.

Conversely, if sources are unknown and unrestricted, the field data alone
cannot identify any generator: for every candidate `Q`, define
`s_k=q_k f_k-Q f_k`. The inverse is informative only when the sources are
known independently or constrained by a separately validated model.

For scaled perturbations with `||delta f_k||_infinity <= epsilon` and
`||delta s_k||_infinity <= eta_s`, fixed exact discounts imply
`||delta M_i||_infinity <= 4 epsilon` and
`||delta y_i||_infinity <= q_max epsilon+eta_s`. If
`a=4 epsilon ||M_i^-1||_infinity < 1`, the usual inverse-perturbation identity
gives

\[
 \|\delta v_i\|_\infty\le
 \frac{\|M_i^{-1}\|_\infty
 (q_{\max}\epsilon+\eta_s+4\epsilon\|v_i\|_\infty)}
 {1-4\epsilon\|M_i^{-1}\|_\infty}.
\]

This bound is conditional on perturbations in both the field and the source.
Known sources are not noise-free merely because they appear on the right
side. Cap sensitivity is the corresponding scalar quotient sensitivity;
the second probe additionally tests compatibility.

## Why debt, credit loss and equity need different sources

The source is the formal JF paper: [He and Xiong, Rollover Risk and Credit
Risk, Journal of Finance 67(2), 391–430 (2012)](https://www.princeton.edu/~wxiong/papers/rollover.pdf).
Let `tau` be remaining maturity, `q=r+xi*k`, `c` the coupon of one bond, and
`L` its spatial generator. The paper's debt equation is

\[
 \partial_\tau d=\mathcal Ld-qd+c.
\]

At a fixed positive maturity slice this becomes

\[
 \mathcal Ld=qd-s_d,\qquad s_d=c-\partial_\tau d.
\]

The maturity derivative is taken at fixed financial parameters and fixed
spatial coordinate/boundary. Recalibrating the contract or moving the
boundary while differentiating adds chain-rule terms; those cannot be
silently absorbed into this fixed-contract formula.

The default-free, liquidity-discounted bond is

\[
 d_0(\tau)=\frac cq+\left(p-\frac cq\right)e^{-q\tau},
 \qquad \partial_\tau d_0=c-qd_0,
\]

with the continuous `q=0` extension `d_0=p+c tau`. Set normalized loss
`Loss=(d_0-d)/p`, with fixed `p>0`. Because `d_0` is spatially constant,

\[
 \partial_\tau\mathrm{Loss}
 =\mathcal L\mathrm{Loss}-q\mathrm{Loss},\qquad
 \mathcal L\mathrm{Loss}=q\mathrm{Loss}-s_L,\qquad
 s_L=-\partial_\tau\mathrm{Loss}.
\]

For the equity field, using the paper's total coupon `C`, tax benefit `pi`,
dividend rate `delta`, and issuance maturity `m`,

\[
 \mathcal LE-rE+g=0,\quad
 g(V)=\delta V-(1-\pi)C+d(V,m)-p.
\]

Thus `s_E=g`; for the normalized field `E/B` with fixed `B`, the source is
`g/B`. It has net-cash-flow-per-time units and can have either sign. A7's
equity is not a homogeneous discounted-hit field, and finite-maturity
normalized loss is not one either. Supplying these two prices to a
homogeneous inverse while omitting their sources changes the equation.

The source-omission witness makes the error concrete. For one active site,
true rates `(left,right)=(2,3)`, both discounts `0.5`, boundaries `(1,0)` and
`(0,1)`, choose running sources `-0.2` and `-0.3`. The forward fields are
`1.8/5.5` and `2.7/5.5`. Using the correct sources recovers `(2,3)`. Falsely
setting both sources to zero yields an admissible different generator
`(0.9,1.35)` which reproduces the fields under that wrong zero-source
contract. Rates are 55% too small and mean first-exit time changes from
`0.2` to `4/9`. A forward check cannot recover a source the caller omitted.

## Continuum two-field inverse and its additional conditions

For a one-dimensional diffusion `L=mu(x) partial_x+D(x) partial_xx`, two
twice differentiable fields give

\[
 \begin{pmatrix} f_1'(x)&f_1''(x)\\f_2'(x)&f_2''(x)\end{pmatrix}
 \begin{pmatrix}\mu(x)\\D(x)\end{pmatrix}
 =\begin{pmatrix}q_1 f_1(x)-s_1(x)\\q_2f_2(x)-s_2(x)\end{pmatrix}.
\]

The two jets must be linearly independent:
`W=f_1' f_2''-f_2' f_1'' != 0`. Then Cramer's rule gives

\[
 \mu=\frac{(q_1f_1-s_1)f_2''-(q_2f_2-s_2)f_1''}{W},\qquad
 D=\frac{f_1'(q_2f_2-s_2)-f_2'(q_1f_1-s_1)}{W}.
\]

An admissible elliptic diffusion requires `D>0`; stability requires `W`
bounded away from zero in appropriately scaled coordinates. A constant
He–Xiong log-state generator additionally requires the recovered `mu,D`
to be constant throughout the interval, with `D=sigma^2/2` and
`mu=r-delta-D`, and with all rewards, discounts and boundary conditions
coming from the same financial contract. If risk-neutral financial
parameters have further sign restrictions, these must also be checked.

This is a pointwise conditional inverse, not a guaranteed operation on
arbitrary price pairs. Differentiation of noisy fields can be ill-conditioned,
and two financial fields may have nearly dependent jets at some states.
The free boundary still needs value matching/smooth fit and contract
admissibility; an inverse on the open continuation region does not by itself
prove those boundary conditions.

Sampling these continuous fields on a grid generally does **not** make them
exact solutions of the discrete Scharfetter–Gummel generator. Its truncation
residual, cap boundary and time semantics must be treated explicitly. A
source corrected to cancel a chosen stencil residual is a different source
contract and must be labelled as such. The experiments here supply finite
CTMC teacher fields directly, and make no claim of exact financial price
recovery by a discrete SG stencil.

## Reproduction and what the evidence establishes

Run from the repository root:

```sh
python -m unittest discover -s qualification/hcsn_boundary_mechanism_20261208 -p test_known_source_compiler.py -v
python qualification/hcsn_boundary_mechanism_20261208/validate_known_source_compiler.py
```

The 12 unit tests cover signed sources, cap compatibility, source omission,
zero-discount identifiability, field/time rescaling, nonfinite inputs,
dimensions, positivity, conditioning/rate budgets and an unseen-source
resolvent. The fixed experiment grid has three sizes `n in {3,9,21}`, two
discount pairs `{(0,0),(0.2,0.7)}`, and two topologies, for 12 cases. Sources
and boundary data are specified independently **before** obtaining teacher
fields. All cases, failures and source-omission evidence are retained in
`known_source_results.json`; hashes of code, tests, theory, results and the
imported generator implementation appear in `known_source_manifest.json`.

The fresh-source holdout checks the recovered operator on a third specified
reward and discount. It is not a language/vision task holdout. Local timing
includes verification and is not an end-to-end training speed comparison.
The full-state target fields, known sources and original-family membership
remain explicit prerequisites. Their acquisition, global neural credit
assignment and multimodal representation learning remain open work.
