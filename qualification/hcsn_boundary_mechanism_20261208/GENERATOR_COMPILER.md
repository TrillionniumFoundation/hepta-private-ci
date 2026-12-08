# BP-free compilation of spatial Hepta dynamics from discounted risk fields

## What this adds

The earlier HCSN research already contains
`qualification/hcsn_rollover_audit_20261206/birth_death_compiler/` on the audited
`origin/research/hcsn-free-boundary-validation-20261207-99105` tree. That compiler
inverts a scalar reset-averaged risk for the **actual spatially varying HCSN
generator**, proposes its bounded conditional drive or context-specific bias,
checks two discounts against one shared-control curve, and qualifies the
implicit-Euler clock and FP32 storage. This implementation does not rediscover
or supersede those results.

The present increment is different: two **full-state** discounted risk fields
directly identify every row of a less constrained spatial generator. It adds
local identifiability and noise bounds, explicit boundary topology, an SG
coordinate inverse, and rejection gates for fixed diffusion and an immutable
force/shared-control family. It constructs hidden transition dynamics, with
more supervised targets and more candidate degrees of freedom than the prior
scalar-control compiler. The original shared-control compiler remains the
appropriate constrained inverse when its narrower targets and family apply.

The result is exact in real arithmetic for a specified finite birth-death
operator. Its prerequisites are two compatible full-state discounted hitting
fields, a common state indexing and boundary convention, numerical resolution,
and positive recovered rates. The implementation checks these algebraic and
numerical conditions and re-solves the complete forward problem before
returning a candidate. It never changes a model checkpoint or production state.

These fields are supervised operator targets. The broad experiment obtains
them from known synthetic generators; an additional hash-bound replay obtains
them from the actual existing source rates. It does not solve their acquisition from raw
text, sound, images, video, or endpoint-only task labels.

## 1. Operator and exact inverse

Let states `1,...,n` be active and `0,n+1` absorbing. At active state i, left
and right transition rates are `a_i>0` and `b_i>0`. For stopping time tau at
either boundary and boundary payoff g, define

\[
f_i^{(k)}=\mathbb E_i[e^{-r_k\tau}g_k(X_\tau)],\qquad r_k\geq0.
\]

The backward equation is

\[
a_i(f_{i-1}^{(k)}-f_i^{(k)})+
b_i(f_{i+1}^{(k)}-f_i^{(k)})=r_k f_i^{(k)}.
\]

For two supplied fields, assemble

\[
M_i=\begin{pmatrix}
f_{i-1}^{(1)}-f_i^{(1)}&f_{i+1}^{(1)}-f_i^{(1)}\\
f_{i-1}^{(2)}-f_i^{(2)}&f_{i+1}^{(2)}-f_i^{(2)}
\end{pmatrix},\qquad
d_i=\begin{pmatrix}r_1f_i^{(1)}\\r_2f_i^{(2)}\end{pmatrix}.
\]

**Proposition.** If every M_i is invertible and
`(a_i,b_i)^T=M_i^{-1}d_i` has strictly positive entries, these rates define the
unique birth-death generator on this fixed graph that realizes both fields.

**Proof.** Any realizing generator must satisfy these two local equations, so
invertibility establishes uniqueness of every row. The computed rates are
nonnegative off-diagonal generator entries and define diagonal `-a_i-b_i`.
On the finite connected chain, absorption occurs almost surely. Consequently
`rI-Q_AA` is a nonsingular M-matrix for every `r>=0`, and the Dirichlet problem
has a unique solution. The supplied fields solve its equations with the stated
boundary values, hence are those expectations. This proves existence as well
as uniqueness. The implementation's tolerances qualify floating-point output;
they are not an exact-arithmetic proof of its stored numbers.

The main construction uses left and right boundary payoffs `(1,0)` and `(0,1)`
at a common positive r. It also supports the same payoff at two different
discounts, subject to the same local rank condition.

### Why genuine two-sided discounted fields have full local rank

For a connected nearest-neighbor chain, the discounted left field L is
strictly decreasing and the discounted right field R strictly increasing.
This follows by applying the strong Markov property at the adjacent state:
reaching a farther boundary first requires reaching the adjacent state first.
Discounting or a positive chance of exiting the other side makes the inequality
strict. Their interior values are positive.

Thus the first column of M has signs `(+,-)` and the second has signs `(-,+)`.
If these columns were dependent, their span would have opposite-sign
components. It could not contain the vector `r(L_i,R_i)` whose components are
both positive. Equivalently, Cramer's numerator
`r[L_i(R_{i+1}-R_i)-R_i(L_{i+1}-L_i)]` is positive and equals
`a_i det(M_i)`, proving `det(M_i)>0`.

This is an identifiability result, not a uniform conditioning bound. Very small
discounts, low-probability remote boundaries, or very fine grids can make the
inverse poorly resolved.

### Zero discount cannot identify time

At r=0 the two exit probabilities satisfy L+R=1. The rows of M are negatives
of one another and the right-hand side vanishes. Multiplying **all** rates by
any positive factor leaves these eventual exit probabilities unchanged, while
changing event timing. More generally, statewise rate scaling preserves
undiscounted harmonic equations. The compiler explicitly refuses two
zero-discount probes; a numerical pseudoinverse cannot recover this lost
information.

### The existing reflecting upper boundary

The actual source rate function clips `up[-1]=0`. This is a reflecting upper
cap, with absorption only at the lower boundary. A right-exit risk is identically
zero on active states, so two-sided risks cannot supply two independent fields.
`BirthDeath` and `RiskProbe` therefore bind an explicit `reflecting_upper`
topology. The final active state is the cap; an unreachable zero-payoff sentinel
is retained only to keep the field array layout uniform.

Two discounts of the lower-exit field can identify the two rates at other rows,
subject to the stated rank and conditioning checks. At the cap there is only
one unknown rate:

\[
a_n(f_{n-1}^{(k)}-f_n^{(k)})=r_k f_n^{(k)},\qquad b_n=0.
\]

The implementation selects the better-resolved of these scalar equations,
then checks that **both** probes agree with this same rate in probability-field
units. A fresh full forward solve checks the complete graph. Different supplied
topologies, nonzero right-cap rates, and incompatible cap targets are refused.
All active left rates and all noncap right rates remain strictly positive.

### Relation to centered and SG diffusion stencils

For spacing h, a centered discretization has

\[
\mu_i=h(b_i-a_i),\qquad D_i=\tfrac12h^2(a_i+b_i).
\]

This describes the centered finite stencil only. The actual HCSN instead uses
node-collocated Scharfetter-Gummel (SG) rate pairs. With
`B(z)=z/(exp(z)-1)` and `Pe_i=mu_i h/D_i`, its unmodified pairs are

\[
b_i=\frac{D_i}{h^2}B(-\mathrm{Pe}_i),\quad
a_i=\frac{D_i}{h^2}B(\mathrm{Pe}_i),\quad
\mu_i=h(b_i-a_i),\quad
D_i=h^2\frac{b_i-a_i}{\log(b_i/a_i)}.
\]

When `a_i=b_i`, the continuous limit is `D_i=h^2 a_i`. The implementation uses
`log1p` near equality. It computes the mean diffusion by scaling before summing:
the regression case `a=b=[2e307,3e307,4e307], h=2` has finite but unequal
diffusions; a naive overflowing mean previously made `inf<=inf` falsely admit
shared diffusion. The corrected gate refuses that case.

General positive rates give state-dependent diffusion. They retain an
`extended_generator` label until an explicitly declared family is checked.
Passing `shared_diffusion=D` requires all inferred pairwise coefficients to
agree with that specified D under the stated tolerance. This is a finite-stencil
membership check, not continuum convergence or full native network identity.

At a reflecting cap the right rate was clipped, so the two-rate inverse is
invalid. Without a declared diffusion, the cap's drift and diffusion cannot
both be identified from its single remaining rate. With fixed D, the compiler
solves the unique scalar equation `B(Pe_n)=a_n h^2/D` by monotone bisection and
sets `mu_n=D Pe_n/h`. This lowering step is a bounded root solve; the local
generator inverse itself remains linear algebra without BP.

### Immutable force and one conditional drive

The source's drift family is narrower still:

\[
\mu_i(u)=\mathrm{REFERENCE}-F_i-\frac{D}{\mathrm{TOP}}u,\quad
u_i=\frac{\mathrm{TOP}}D(\mathrm{REFERENCE}-F_i-\mu_i).
\]

`lower_to_shared_control` receives the existing F, fixed D, grid spacing and
physical constants. It does not fit or change F. The inferred `u_i` must agree
with one scalar within a declared drift residual budget, and that scalar must
lie in the declared interval, normally `[-30,30]`. The result binds the supplied
geometry with a SHA-256 identifier. A fixed-D spatial drift perturbation passes
the SG gate but fails this force/control gate in the executed counterexample.

The actual source replay uses `D=0.004`, `TOP=1.3`, `REFERENCE=0.48`, 26 states
and `h=0.05`. It reads the unchanged `varpro_pilot/source/model.py` and
`geometry.npz` only after checking their upstream manifest hashes. No target
force is altered to accommodate the recovered rates.

This admission is for **one fixed conditional context**. In the earlier bounded
drive network, the same stored weights must still realize controls across
inputs through `u=30*tanh((W_input x+b+W_recurrent y)/30)`. At its saturation
endpoint a finite raw bias does not exist. The immutable bundle used here is
the newer moving-boundary task source; it shares the SG rate function and force
but its complete controller adds boundary-level terms to the bounded q, and the
moving-boundary arm also adds velocity. Its total u is not automatically
bounded by 30. The default interval therefore checks the declared old bounded
drive subfamily, not every possible controller in that newer source.

No complete cross-input controller mapping is certified by replaying a common
rate function at fixed u. FP32 storage, changed recurrent trajectories, reset,
and retention are separate obligations. A geometry hash binds supplied bytes;
it does not by itself prove their historical provenance.

### The clock is part of the target

All fields here use continuous-time generator hitting times. The existing
implicit-Euler event timestamps instead satisfy
`h_step(r)=z h_CT((1-z)/dt)`, `z=exp(-r dt)`, as already derived and independently
qualified by the older compiler. A discrete-time field cannot be passed to this
continuous-time inverse under its nominal discount without that conversion.
This package does not silently switch the event clock.

### Price tables are not automatically homogeneous hitting fields

The two input probes here satisfy `Q f = r f` in the active domain. Equity with
running cash flows has an inhomogeneous source term, and finite-maturity debt
also has a maturity derivative and terminal condition. Calling those price
tables “Call” and “Put”, or rescaling them into `[0,1]`, does not remove these
terms. The existing equity/debt-loss tables therefore cannot be passed directly
as the two probes of this compiler. A price-field inverse must include the
known forcing and time derivative in its right-hand side and revalidate the
relevant forward problem; it is a separate extension.

## 2. Sensitivity and admissibility

The compiler checks each smallest singular value against an absolute threshold
on the original probability scale, and applies a caller-specified condition
number ceiling. It rejects nonpositive or over-budget rates, then independently
solves both full Dirichlet problems using the returned rates. Rejection due to
the conditioning threshold means unresolved arithmetic, not mathematical
impossibility. A pair of individually probability-valued target fields can
still be incompatible: for one active state, L=R=0.8 at positive discount
requires negative rates and is rejected.

Suppose each supplied field entry changes by at most epsilon, including its
boundary entries. Fixed exact boundaries only make the following bound more
conservative. Then

\[
\|\Delta M_i\|_\infty\leq4\epsilon,\qquad
\|\Delta d_i\|_\infty\leq r_{\max}\epsilon.
\]

Writing `c_i=||M_i^{-1}||_infinity` and `z_i=(a_i,b_i)`, if
`4 epsilon c_i<1`, the inverse perturbation identity gives

\[
\|\Delta z_i\|_\infty\leq
\frac{c_i\epsilon\,[r_{\max}+4\|z_i\|_\infty]}
{1-4\epsilon c_i}.
\]

This also preserves positivity if its right side is below the smaller original
rate. The implementation reports the bound without claiming outward rounding.
Additional discounts and held-out boundary payoffs test whether a fitted noisy
pair represents the intended law. Extra independent probes can support an
overdetermined positive least-squares extension, but that would be a new
estimation problem with extra data and must be compared as such.

## 3. Executed validation

`python -m unittest -v test_generator_compiler.py` passes **20 tests** covering
two-sided and two-discount inversion, zero-discount nonidentifiability,
degenerate probes, incompatible targets, rate/conditioning budgets, noise
bounds, known one-state finite-horizon laws, both boundary topologies, SG
conversion, the overflowing-mean counterexample, fixed-force/control admission
and rejection, and invalid inputs. These are operator tests, not multimodal
accuracy measurements.

`python generator_compiler.py` evaluates 36 combinations of 7, 15 and 31 active
states; constant, spatial-drift and heterogeneous-diffusion laws; and discounts
0.05, 0.2, 1 and 4. Results are in `results.json` with the executed source hash.

| Check | Maximum observed error |
|---|---:|
| Relative rate error, two sides at the same discount | 2.52e-13 |
| Relative rate error, one side at two discounts | 5.63e-13 |
| Held-out discounts and boundary payoffs | 1.86e-14 |
| Finite-horizon absorption via independent uniformization | 3.03e-14 |
| Full supplied-field re-solve | 7.11e-15 |

The largest local condition number was approximately 1.86 million. Increasing
all rates threefold changed undiscounted fields by at most 2.0e-15 but changed
the r=0.2 field by as much as 0.1434, demonstrating the timing information that
discounting adds.

The fixed noise study uses 24 independent perturbations at each of five
amplitudes on a 31-state heterogeneous law:

| Field error bound | Largest relative rate error | Largest held-out risk error |
|---|---:|---:|
| 0 | 3.41e-14 | 2.94e-15 |
| 1e-12 | 4.59e-9 | 1.05e-10 |
| 1e-9 | 4.65e-6 | 9.76e-8 |
| 1e-6 | 4.54e-3 | 9.95e-5 |
| 1e-4 | 8.55e-1 | 1.19e-2 |

All 120 candidates had positive rates and matched their own supplied fields.
At error 1e-4, that is compatible with an 85.5% relative rate deviation. A small
interpolation residual therefore cannot replace target uncertainty and
out-of-pair law validation. For the positive-noise experiments, observed
rowwise rate changes remained below the stated perturbation bound; the largest
observed ratio was about 0.761. Bounds at the largest noise level guarantee
positive rates for 28 of 31 rows, even though all observed candidates happened
to remain positive.

An initial full-grid construction failed **before inversion** because its
larger spatial drift produced negative centered-stencil rates on the coarsest
mesh. This failure and the uniform pre-execution correction of the drift
coefficients are retained in `results.json`. Positive continuum diffusion does
not by itself establish finite-stencil admissibility.

Six additional two-absorbing-boundary SG cases reconstruct drift to at most
2.71e-14 and diffusion to 4.64e-15. All three shared-D cases pass the declared
`D=0.08` gate; all three spatial-D cases fail it. The 24 reflecting-upper SG
cases use three grid sizes, two diffusion families and four discounts; they
compile same-side fields at `r` and `1.7r`.

| Reflecting-upper SG check | Maximum observed error |
|---|---:|
| Relative rate error | 1.28e-10 |
| Held-out discounted field | 9.01e-14 |
| Independent finite-horizon absorption | 3.51e-13 |
| Supplied-field full re-solve | 5.61e-15 |
| Recovered drift when declared shared D is admitted | 1.11e-10 |

All 12 shared-D cases are admitted; all 12 spatial-D cases are refused by the
fixed-D gate. The final right rate remains exactly zero in every reflecting
candidate.

The actual 26-state source replay retains all four declared controls:

| Original u | Free generator relative rate error | Fixed-D/force membership |
|---:|---:|---|
| -20 | 7.70e-8 | Admitted; recovered u differs by 6.4e-12 |
| -5 | 1.36e-8 | Admitted; recovered u differs by 2.0e-12 |
| 5 | 5.20e-8 | Admitted; recovered u equals 5 at displayed precision |
| 20 | 2.47e-7 | Refused at the declared fixed-D tolerance |

Every free generator reproduces held-out risks to at most 2.89e-15. At u=20,
however, small upward rates amplify relative arithmetic error: the inferred
interior D differs by 1.85e-8 relatively, exceeding the `rtol=1e-8` gate (with
`atol=1e-12`). This is retained as a numerical refusal, not evidence that the
original physical law is infeasible. Neither tolerances nor target discounts
were changed to make it pass. The three admitted source cases have drift
residuals no larger than 3.67e-14. A nearly exact field residual alone therefore
does not establish accurate small rates or strict parameter-family membership.

## 4. What is now actionable and what remains

The algebraic compilation is O(n), consisting of n independent 2-by-2 solves.
The current reference validates with dense O(n^3) Dirichlet solves; a native
tridiagonal solver can reduce that validation to O(n). The reported experiment
wall time, approximately half a second in this environment, includes the small
operator suite and is **not** a measured speedup over training.

This supplies a BP-free full-field inverse for a family of hidden spatial
dynamics, alongside the already existing constrained scalar compiler. Applying
it to a task requires learning or measuring full-state risk
targets, binding those targets to the actual state/mesh identity, enforcing the
real parameter tying, and validating the resulting complete network. It does
not bypass representation identifiability or provide all hidden-layer targets
from an input/output pair.

Target acquisition can dominate the inverse. If first-hit trajectories can be
started at every state, a single trajectory supplies both discounted probe
values, each in `[0,1]`. A Hoeffding/union-bound calculation gives the sufficient
worst-case budget `m >= log(4n/delta)/(2 epsilon^2)` trajectories **per starting
state** for all `2n` means to be within epsilon with probability at least
`1-delta`. This is a conservative sufficient bound, not a necessary empirical
sample count. Reusing trajectories, known dynamics, variance information or
structural priors can improve it. Endpoint-only observations from one reset
law also do not automatically provide the required statewise interventions.
A task-speed claim must charge target acquisition, not just the O(n) inverse.

First-hit fields also cannot identify the post-hit reset kernel or refractory
law: changing what happens after tau leaves every expectation stopped at tau
unchanged. Reset programming needs post-event or renewal observations. A
compiled first-hit generator should therefore connect to the already-derived
reset/renewal operator, not replace it silently. Downstream NDU values and
retention must be re-evaluated under the complete edited process.
