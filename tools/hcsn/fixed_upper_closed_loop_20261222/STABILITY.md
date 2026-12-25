# Probability invariance, renewal mixing and small-feedback stability

These results concern the exact-real fixed-H discrete model in
[closed_loop.py](closed_loop.py), with the law and clock defined in
[THEORY.md](../fixed_upper_temporal_20261222/THEORY.md). They separate
instantaneous cost-equilibrium contraction, population mixing, and stability
of the full feedback network. Numerical evaluation of a sufficient bound
is a separate step; failure of a sufficient inequality does not prove
instability.

## 1. An invariant compact state domain

For cell `i`, choose its compact compatible-cost interval `[K_lo,K_hi]`
inside the positive admissible domain. Define
`b_lo=beta(K_hi)` and `b_hi=beta(K_lo)`. The constructor checks complete
reset support at both endpoints. The reset index is monotone in boundary,
so it is admissible throughout their interval.

Let `z_i=(active_i,refractory_i)` contain `N_i+M_i` masses and put

\[
 \mathcal S=\prod_i\left([b_{\rm lo,i},b_{\rm hi,i}]
 \times\{z_i\ge0:\boldsymbol1^Tz_i=1\}\right).
 \tag{1}
\]

This is a compact set. For any finite common external input and admitted
controller parameters, the cost equilibrium has its unique solution in
the cost box. The target boundary is in the boundary interval, and
`b^+=q b+alpha t`, with `q=exp(-gamma dt)`, `alpha=1-q`, preserves it.
The implicit population step and FIFO transfer are nonnegative and
mass-preserving. Consequently the network maps `S` into itself.

The initializer lies in this set. It does not learn physical constants or
the initial population. Values on the boundary of the probability simplex
are allowed; derivative formulas use the smooth finite-measure extension
of the equations, while physical perturbations have zero mass sum in
each cell.

At fixed finite horizon, mesh, clock and fixed physical constants, this
map is C1 on an open extension of the admitted domain. On compact
parameter/input sets all finite-horizon Jacobians are bounded, by the
implicit-function theorem for the cost equilibrium, nonsingularity of the
population M-matrix and composition. The quantitative bounds below expose
why these Jacobians need not be small or uniform under grid refinement.

## 2. The conditional population kernel

Conditional on an old boundary `b` and target `t`, the mass step is linear:

\[
 z^+=P(b,t)z,\qquad B=(I-dt Q(b,v))^{-1},\qquad
 v=\alpha(t-b)/dt.
 \tag{2}
\]

The active block is `B`; old refractory slot zero is deposited as `d_R(b+)`;
other refractory slots shift; the new last slot is
`ell^T active`, where `ell^T=dt*c*e_0^T B=1^T-1^T B`.
Thus `P` is column-stochastic. Its one-step induced l1 norm is one.
FIFO columns with different remaining clocks can have disjoint supports,
so a one-step strict contraction generally cannot hold.

### Explicit uniform bounds for the active resolvent

For one cell let `L_min=H-b_hi`, `L_max=H-b_lo`, boundary width
`W=b_hi-b_lo`, `h=1/N`, and `v_max=alpha W/dt`. Put

\[
 d_{\min}=D/L_{\max}^2,\quad d_{\max}=D/L_{\min}^2,
 \quad Z=hL_{\max}(|\mu|+v_{\max})/D.
\]

For the Bernoulli function `B_SG(z)=z/(exp(z)-1)`, define

\[
 r_*={d_{\min}\over h^2}B_{\rm SG}(Z)>0,\quad
 r^*={d_{\max}\over h^2}B_{\rm SG}(-Z),\quad
 c^*={2d_{\max}\over h^2}B_{\rm SG}(-Z/2),
\]
\[
 q_* =\max(2r^*,r^*+c^*),\qquad
 \eta={dt\,r_*\over1+dt\,q_*},\qquad
 \beta_*={\eta^{N-1}\over1+dt\,q_*}>0.          \tag{3}
\]

Every nearest-neighbor rate is at least `r_*`, each active outgoing rate
is at most `q_*`, and every entry of the resolvent `B` is at least `beta_*`.

**Proof.** `B_SG` is positive and decreasing; the face Peclet numbers have
absolute value at most `Z` (half that at the absorbing half-cell face).
The rate bounds follow. The nonnegative matrix `R=Q+q_* I` has column sums
at most `q_*`. Hence

\[
 B={1\over1+dt q_*}
 \sum_{k\ge0}\left({dt R\over1+dt q_*}\right)^k.
\]

For indices `i,j`, a nearest-neighbor path of length `|i-j|` contributes
at least `eta^|i-j|/(1+dt q_*)`. Since `0<eta<1` and `|i-j|<=N-1`, (3)
is a uniform entrywise lower bound. This proof also covers time-varying
admitted boundaries and targets. ∎

### A FIFO-aware multi-step Doeblin bound

Let `L=1+max_i M_i`, and compute (3) for every cell. Then any admissible
sequence of conditional mass kernels satisfies, for cell `i`,

\[
 \Pi_i=P_{i,k+L-1}\cdots P_{i,k}
 \ \ge\ \beta_{*,i}^{L}
 \begin{pmatrix}\boldsymbol1_{N_i}\\0_{M_i}\end{pmatrix}
 \boldsymbol1^T.                                  \tag{4}
\]

**Proof.** An initially active mass can reach any chosen active row in the
first step with probability at least `beta_*` and stay there in every
remaining step with that lower bound. An initially refractory mass is
released within at most `M_i` steps into a nonnegative unit-sum deposit.
At least one subsequent resolvent step remains; it sends at least `beta_*`
to each chosen row, followed by possible self-transitions. In either case
`beta_*^L` is a valid common lower bound. ∎

Write `epsilon_i=N_i beta_*,i^L` and `epsilon=min_i epsilon_i>0`. Removing
the common mass in (4) leaves a nonnegative remainder with each column sum
`1-epsilon_i`; normalization by this positive number makes it stochastic.
For every zero-total-mass perturbation,

\[
 \|\Pi_i\Delta z_i\|_1\le(1-\epsilon_i)\|\Delta z_i\|_1.
 \tag{5}
\]

This is a uniform population mixing statement for given boundary/target
trajectories, not yet a full feedback-network result. The elementary bound
can be extremely conservative; its logarithm should be evaluated without
underflow. A floating-point zero obtained for `epsilon` cannot be reported
as a positive measured contraction margin.

## 3. Computable sensitivity bounds for the population kernel

For the Bernoulli function, `-1<B_SG'(z)<0` for finite `z`. Its derivative
is negative because `exp(z)(1-z)-1<0` away from zero, and the identity
`B_SG(-z)=B_SG(z)+z` gives the lower bound. The value at zero follows by
continuity. Using the geometric derivatives in the temporal theory, set

\[
 R_b={d_{\max}\over h^2 L_{\min}}
       [2B_{\rm SG}(-Z)+Z],\quad
 C_b={2d_{\max}\over h^2 L_{\min}}
       [2B_{\rm SG}(-Z/2)+Z/2],
\]
\[
 Q_b^*=\max(4R_b,2R_b+C_b),\qquad
 Q_v^*={4\over h L_{\min}}.                       \tag{6}
\]

These bound `||partial_b Q||_1` with velocity held independent, and
`||partial_v Q||_1`, respectively. Each internal rate derivative contributes
opposite off-diagonal/diagonal entries; the absorption derivative appears
only in the lower diagonal of the active killed generator. This gives the
column-norm factors in (6).

The cardinal cubic deposit has

\[
 \|d_R'(b)\|_1\le D_R^*
 ={3(H-R)\over2h L_{\min}^2}.                    \tag{7}
\]

On one unit shift interval the sum of absolute spline derivatives is
`1+2s-2s^2<=3/2`, and the reset index derivative is
`-(H-R)/(h L^2)`, proving (7).

Differentiating `B=(I-dt Q)^-1` gives
`partial B=B dt(partial Q)B`. Since `||B||_1<=1`, the derivative of the
active-plus-absorbed column has l1 norm at most `2dt||partial Q||_1`;
the event derivative is minus the active mass derivative's sum. Applying
the boundary/velocity chain and the new-frame reset yields

\[
 H_b=\max(2dt Q_b^*+2\alpha Q_v^*,\ q D_R^*),\qquad
 H_t=\max(2\alpha Q_v^*,\ \alpha D_R^*).          \tag{8}
\]

Thus, throughout the boundary/target box,

\[
 \|P(b,t)-P(\widetilde b,\widetilde t)\|_1
 \le H_b|b-\widetilde b|+H_t|t-\widetilde t|.
 \tag{9}
\]

The maxima in (8), instead of a sum, use the disjoint source columns:
the active columns depend on the generator while only old queue slot zero
depends on the deposit. For several cells take the largest `H_b,H_t`.
These are explicit conservative bounds, not sampled Jacobian maxima.

## 4. Feedback gain supplied by the cost-equilibrium theorem

For the current controller, only `s_i=sum y_j active_ij` depends on the
population. Let `L_phi`, `M_phi` and `B_beta` be the uniform cost, physical-
coordinate and inverse-boundary bounds in
[COUPLED_BOUNDARY.md](../fixed_upper_cost_20261222/COUPLED_BOUNDARY.md).
Using the actual fixed controller matrices, define the nonnegative matrices

\[
 \overline G=\operatorname{diag}(\Delta_i/4)
       \sum_\phi |W^\phi|\operatorname{diag}(L_{\phi,j}),
 \qquad X=\operatorname{diag}((H_i-x_{{\rm lo},i})/4),
\]
\[
 \overline H=\operatorname{diag}(\Delta_i/4)
 \left[|V|+\sum_\phi |W^\phi|\operatorname{diag}(M_{\phi,j})X\right],
\]
\[
 \overline T=\operatorname{diag}(B_{\beta,i})
             (I-\overline G)^{-1}\overline H.     \tag{10}
\]

The admitted cost contraction bound is below one, so the inverse in (10)
is nonnegative. The implicit cost derivative and scalar inverse give
`|partial_s t|<=Tbar`. For two unit-mass populations, their mass difference
has zero total, and the summary coefficients range from zero (refractory)
to `1-1/(2N_i)`. Therefore

\[
 |s_i-\widetilde s_i|\le\kappa_i\|z_i-\widetilde z_i\|_1,
 \qquad \kappa_i={1-1/(2N_i)\over2},\qquad
 g=\|\overline T\operatorname{diag}(\kappa_i)\|_\infty.
 \tag{11}
\]

At a common external input,
`max_i |t_i-tilde_t_i|<=g max_i ||z_i-tilde_z_i||_1`.
There is no direct old-boundary term in this controller summary. Adding
feedback from physical moments or actual Call/Risk populations would require
the corresponding extra boundary derivative and a revised bound.

## 5. A quantitative full-feedback sufficient condition

Compare two trajectories with the same controller and external inputs.
Let `B_k=max_i |b_i-tilde_b_i|` and
`P_k=max_i ||z_i-tilde_z_i||_1`. Equations (8)-(11) give the one-step bound

\[
 \begin{pmatrix}B_{k+1}\\P_{k+1}\end{pmatrix}
 \le A(g)\begin{pmatrix}B_k\\P_k\end{pmatrix},\qquad
 A(g)=\begin{pmatrix}q&\alpha g\\H_b&1+H_t g\end{pmatrix}.
 \tag{12}
\]

Its bottom-right entry prevents a useful one-step strict contraction.
Retaining the multi-step mixing term instead gives the stronger block bound

\[
 \begin{pmatrix}B_{k+L}\\P_{k+L}\end{pmatrix}
 \le M(g)\begin{pmatrix}B_k\\P_k\end{pmatrix},\qquad
 \boxed{M(g)=A(g)^L-\epsilon e_2 e_2^T}.          \tag{13}
\]

**Proof.** Unroll the population difference along the first trajectory's
conditional kernels. The propagated initial difference has norm at most
`(1-epsilon)P_k` by (5). At intermediate step `r`, the kernel-difference
forcing has norm at most `H_b B_(k+r)+H_t g P_(k+r)`, and later stochastic
kernels have norm at most one. Bound the intermediate differences by
`A(g)^r(B_k,P_k)`. This is exactly the second row of `A(g)^L` with
`epsilon P_k` removed. The first row is the usual boundary recurrence.
All matrix entries in (13) remain nonnegative. ∎

**Theorem — same-input joint stability.** Compute the explicit two-by-two
matrix (13). If

\[
 M_{11}<1,\qquad M_{22}<1,\qquad
 M_{12}M_{21}<(1-M_{11})(1-M_{22}),               \tag{14}
\]

choose any positive weight `w` satisfying

\[
 {M_{12}\over1-M_{11}}<w<{1-M_{22}\over M_{21}}.
 \tag{15}
\]

Then, with `c=max(M11+M12/w, M22+w M21)<1`,

\[
 \max(B_{k+L}/w,P_{k+L})
 \le c\max(B_k/w,P_k).                           \tag{16}
\]

For the present nondegenerate law `H_b>0`, hence `M21>0`; (15) is well-defined.
If a degenerate variant has a zero entry, the corresponding row inequality
can be checked directly. This condition uses a finite matrix power and
explicit scalar inequalities, rather than an unspecified spectral-radius
assumption. Intermediate-time differences are bounded by the finite powers
in (12), giving geometric decay over all blocks.

The domain is nonempty. At zero feedback `g=0`,

\[
 M(0)=\begin{pmatrix}
 q^L&0\\H_b(1-q^L)/(1-q)&1-\epsilon
 \end{pmatrix},                                 \tag{17}
\]

which satisfies (14); continuity gives an open neighborhood of sufficiently
small positive `g`. Setting the state feedback `V` and field-coupling `W`
to zero produces `g=0`, while external-input weights may remain nonzero.
Thus this includes a driven renewal network with stable population laws.
It does not assert that the default or trained parameters satisfy (14).

An explicit, although often much more conservative, nonzero sufficient
gain can be written without root-finding. Put

\[
 S_L=(1-q^L)/(1-q),\quad w_0=\epsilon/(2H_b S_L),\quad
 d_0=\min(1-q^L,\epsilon/2),
\]
\[
 J=\max(\alpha/w_0,H_t),\quad C_0=1+w_0H_b,\quad
 g_{\rm safe}=\min\left\{J^{-1},
 {d_0\over2LJ(C_0+1)^{L-1}}\right\}>0.          \tag{18}
\]

For `0<=g<=g_safe`, the `diag(w_0,1)`-weighted matrix norm of `M(0)` is at
most `1-d_0`. A telescoping bound for `A(g)^L-A(0)^L` is at most
`L g J (C_0+1)^(L-1)<=d_0/2` in that norm, proving contraction. This
quantifies mathematical nonemptiness; its size may be unusably small.

## 6. Finite-horizon sensitivity without a contraction claim

Even when (14) fails, (12) is a finite computable bound for same-input
state differences. For input perturbations, the same implicit calculation
gives the target-input bound

\[
 \overline T_u=\operatorname{diag}(B_\beta)
 (I-\overline G)^{-1}\operatorname{diag}(\Delta_i/4)
 \left[|U|+\sum_\phi|W^\phi|\operatorname{diag}(M_\phi)X|E|\right].
 \tag{19}
\]

Write `g_u=||Tbar_u||_infinity`. Then an external-input difference of
size `u_k` adds at most `(alpha*g_u, H_t*g_u)^T u_k` to (12).
Finite products and sums of these explicit two-by-two matrices bound the
trajectory derivative. Parameter perturbations use the corresponding
direct target derivative from the implicit VJP, bounded on the declared
compact parameter/input set. This proves finite-horizon differentiability
without claiming that the products remain small.

Every cell preserves its total mass. A full ambient Jacobian therefore
has conserved-mass directions; an unconstrained spectral-radius calculation
can retain unit modes even when probability differences contract. Stability
claims must restrict to the per-cell zero-total-mass tangent space.

## 7. Actual size of the bound for the default configuration

The formulas above were evaluated for the default three-cell physics,
`N=16`, `M=4`, `dt=.025`, `gamma=5`, cost box `[.05,.8]`, and the default
five-input controller. The positive, extremely small constants were retained
with 1,100 decimal digits in mpmath. Endpoint locations and the controller's
existing inflated bounds were initialized from the retained binary64
implementation; this is a numerical evaluation, not an outward interval
proof of those inputs.

| Quantity | Evaluated value |
| --- | ---: |
| Block length `L` | 5 |
| Boundary box | `[-.844183015368, -.047801433029]` |
| Uniform Peclet bound `Z` | 22.01471495 |
| Minimum nearest-neighbor rate `r_*` | `7.19337345e-9` |
| Maximum outgoing-rate bound `q_*` | 108.9816063 |
| `log10(beta_*)` | -155.3140733 |
| `log10(epsilon)` | -775.3662467 |
| Kernel shape bounds `H_b`, `H_t` | 26.55165719, 8.365994260 |
| Default target-feedback gain bound `g` | .07900797910 |
| Default block-bound entries `M11`, `M22` | 4.862049500, 20.17796673 |
| `log10(g_safe)` from (18) | -1554.629974 |

The explicit nonzero gain in (18) passes (14) in that high-precision bound
calculation. It is far below binary64's representable positive range and
has no practical claim as a default training budget. **The current default
controller does not pass this sufficient global-contraction test.** That
failure is inconclusive about its actual stability; bounded states and
finite-horizon BP do not require this stronger property.

For perspective, a separate binary64 diagnostic computed the exact finite
matrix product for one *frozen* conditional kernel at the midpoint-cost
boundary `b=-.524022238634`, with zero boundary velocity. Its Dobrushin
coefficient was evaluated as `1-min_(r,s) sum_j min(P^k[j,r],P^k[j,s])`:

| Kernel steps | Model time | Dobrushin estimate |
| ---: | ---: | ---: |
| 5 | .125 | .9999998332388464 |
| 20 | .5 | .9994664472773452 |
| 50 | 1.25 | .9582586812993974 |
| 100 | 2.5 | .5751734430182123 |
| 200 | 5 | .03569503098986626 |

The largest computed column-mass discrepancy was `2.85e-14`. These values
are conditional-kernel diagnostics, not uniform bounds over boundary paths
or feedback networks. They show how conservative the whole-box elementary
path bound can be; they cannot replace it inside a global theorem without
additional uniform control or verified enclosures.

## 8. Stable distributions and continuing spiking are compatible

For constant external input, if (14) holds, the block map on the compact
domain (1) is a contraction in the metric (16). It has a unique fixed point.
The one-step map commutes with its own block iterate, so it maps that unique
fixed point to itself; hence there is one globally attracting one-step
equilibrium. This proves distributional stability under the stated condition.

At this equilibrium the actual and target boundaries agree because
`alpha>0`. Each frozen active generator still has strictly positive
absorption and reset connectivity. Its per-step event mass is positive and
its event rate is

\[
 j_i^*=\frac1{\tau_i+dt+m_{Q,i}(b_i^*)}>0,       \tag{20}
\]

by the independently derived renewal identity. Individual realizations
continue to reach the boundary, enter refractory state and return at reset
while the population law stays stationary. A nonzero stationary event flow
does not require a population limit cycle or an autonomous scalar ODE
oscillation. This is the precise sense in which continuous spiking and a
stable population state can coexist in the present model.

The existing single-cell numerical record separately observes repeated
renewal (about 16.8 expected events over 20 model-time units); that run is
not a verification of (14) for the default feedback network. Sharper useful
feedback bounds, global temporal contraction of trained parameters, and
uniform continuum-gradient limits remain distinct research questions.
