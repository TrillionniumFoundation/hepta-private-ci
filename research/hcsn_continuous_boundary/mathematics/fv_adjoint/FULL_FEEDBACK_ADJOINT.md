# Full finite-horizon convergence of the actual FV/B3/FIFO gradients

## Result and limits

This note assembles the **actual** centered finite-volume transition,
half-cell absorption, cubic B3 initial/reset deposition, deterministic FIFO,
and explicit boundary-feedback update. On every fixed finite physical
horizon, its exact-arithmetic derivatives in all **76 hidden parameters**
converge to the derivatives of the continuous finite-corridor network. This
includes the eight initial-boundary parameters, every later reset, and the
changing distribution of reset births. It also covers the amplitudes of a
fixed finite physical-time ZOH input partition. Smooth boundary readouts,
the 80 readout weights, the ten offsets, and smooth finite-sample losses
inherit finite-vector gradient convergence.

There is no convergence-rate claim, fixed-FP32 refinement theorem, task
accuracy or training-speed claim, or stability statement uniform in time
or unbounded weights. The conclusion concerns derivatives of the declared
continuous model; its analytical C/R fields are not asserted to solve the
finite chain's Bellman equation. It does not claim norm convergence of a
mesh-dependent internal adjoint array without specifying its embedding.

The genuinely new obstacle relative to the earlier first-window result is
the initial/reset B3 derivative, whose l1 norm grows like 1/h. The proof
below controls it by spatial regularity of the **full future-value
function**, including every future reset. It never assumes a uniform
Fisher-information bound for the B3 birth law.

### Noncircular dependency order

1. The finite Markov maximum principle bounds the full future value Q.
2. An interior cutoff and an explicitly proved off-diagonal walk estimate
   bound spatial derivatives near every reset point, using only bounded Q.
3. Those interior bounds give time regularity of the reset continuation.
   Release value matching gives a uniformly Lipschitz lower-wall payoff.
4. Typed first-exit CDF summation by parts bounds full backward gradients.
5. Exact finite-chain differentiation yields a drift kernel and a reset
   insertion operator. Their limits give feedback-operator norm convergence.
6. A weakly singular Volterra resolvent gives all hidden/input derivatives.

In particular, Step 2 does **not** use the lower-wall payoff's as-yet
unproved time regularity. Matching is imposed at **release only**. The
actual C/R fields generally jump at lower firing; the resulting terminal
boundary layer is retained in the 1/sqrt(time) estimate in Step 4.

## 1. Model, fields, inputs, and prerequisite results

Use active centers y_k=(k+1/2)h, k=0,...,N-1, a finite corridor (0,L),
D=sigma^2/2>0, and Delta=tau/m, with

\[
 h\downarrow0,\qquad
 0<\lambda_-\le\Delta/h^2\le\lambda_+<1/(3D).
 \tag{1}
\]

The reference boundary is piecewise linear on each numerical grid,
`b_{j+1}=b_j+Delta*v_j`, and its relative active drift is beta_j=mu-v_j.
The actual compact boundary box gives a uniform speed bound and a positive
reset gap:

\[
 |v_j|\le M,\qquad \eta<a-b_j<L-\eta.
 \tag{2}
\]

Initially every cell has B3 deposition at fixed physical a. There is no
initial age mass. A lower event enters the last age bin; release occurs
exactly tau after its grid event time, and deposition uses the **new**
boundary at the release endpoint. An upper event enters permanent escape.
All sufficiently fine grids obey the actual positivity/CFL conditions.

For a local moment, write F(y,b) for its active field, G(u,b) for its age
field at remaining time u, and zero for its escape field. On the compact
domain suppose F has bounded spatial derivatives through order four and
bounded continuous boundary derivatives, while G has bounded continuous
first derivatives in remaining time and boundary. Assume the release
identity

\[
                 G(0,b)=F(a-b,b).                 \tag{3}
\]

Both actual QVI channels satisfy these assumptions: the active Call is an
affine/exponential function of y, the active Risk is an analytic amplitude
times 2 exp(-kappa*y)-exp(-2*kappa*y), and the age fields are exponential in
remaining time. At release, the Call's reset value minus intervention value
is its active value at g=a-b, and Risk has the same amplitude and reset
shape on the two sides. At firing, F(0,b) and G(tau,b) need not agree and
are **not** assumed to agree.

The controller is the actual smooth finite-dimensional map

\[
 v(t)=\mathscr F(x(t),b(t),m(t);\vartheta),
 \quad\vartheta\in\mathbb R^{68},\quad
 b(0)=B_-+(B_+-B_-)\operatorname{sigmoid}(\gamma),
 \quad\gamma\in\mathbb R^8.                      \tag{4}
\]

Its input, biases, gains, and allowed links retain their declared shapes.
All parameters and a physical horizon T are fixed under refinement. Input
directions are amplitudes of a **fixed physical ZOH partition**, using
repeated samples on a nested grid or cell averaging. No point-sampling
operator on arbitrary L-infinity equivalence classes is invoked.

We use the previously established
[forward theorem for this exact scheme](prerequisites/ACTUAL_FORWARD_CONVERGENCE.md),
its [continuous corridor well-posedness prerequisite](prerequisites/CONTINUOUS_CORRIDOR_WELLPOSEDNESS.md),
and the [continuum C1 result](../FULL_RENEWAL_SENSITIVITY.md). The inherited
snapshots are unchanged; their original GitHub commit, paths, and byte
hashes are in [prerequisite provenance](prerequisites/PROVENANCE.json).
The forward theorem gives uniform boundary
convergence, fixed-time phase-law convergence, and observation L1
convergence. The controller then also gives v_h -> v in L1. All are
uniformly bounded. The first-cohort bounds used in Section 5 are proved in
[the nonautonomous cohort note](NONAUTONOMOUS_COHORT.md); they do not
presuppose any reset result.

## 2. Full backward value and the maximum principle

Fix a grid observation time t. Prescribe the entire reference boundary
sequence, including its future values. Let Q_h(s,y;t) be the conditional
expectation of the terminal phase field, starting **active** at (s,y),
under the complete process, including every later refractory period and
reset. This conditional value does not recalculate the mean-field
controller from a single trajectory. The reference boundary is
deterministic and fixed in this definition.

Let q_h(u;t) be the conditional terminal value immediately after a lower
event at grid time u. Put g_h(s)=a-b_h(s), and let D_h(g) denote B3
deposition applied to a vector. Then exactly

\[
 q_h(u;t)=
 \begin{cases}
  D_h(g_h(u+\tau))Q_h(u+\tau,\cdot;t),&u+\tau\le t,\\
  G(\tau-t+u-\Delta/2,b_h(t)),&u+\tau>t.
 \end{cases}                                      \tag{5}
\]

The midpoint occurs in the **age observation**, not in the release time.
The active backward recursion is

\[
 Q_j=P^{\rm kill}_{\beta_j}Q_{j+1}
              +\Delta q_*e_0q_h(t_{j+1};t),
 \quad q_*=2D/h^2,\qquad Q_n=F(\cdot,b_h(t)).        \tag{6}
\]

Here the killed matrix is exactly the actual active transition, including
its endpoint stays. The full active/age/escape transition is stochastic.
Therefore, before making **any** regularity assertion about q_h,

\[
       \|Q_h\|_\infty,\ \|q_h\|_\infty\le C_F.     \tag{7}
\]

This also follows by finite backward induction on the full state space.
The number of possible events per path is at most 1+floor(T/tau); no
infinite-renewal argument is hidden in (7).

## 3. Reset-interior regularity from bounded values alone

### 3.1 A proved off-diagonal derivative bound for the free walk

On the whole lattice, the free step has probabilities

\[
 p_\pm=r_h\pm\beta_j\Delta/(2h),\quad
 p_0=1-2r_h,\qquad r_h=D\Delta/h^2.
 \tag{8}
\]

For sufficiently fine grids these probabilities are uniformly positive,
and p_0^2>p_+p_-. A three-term sequence satisfying this inequality is log
concave. Convolution preserves log concavity: its Toeplitz matrix has
nonnegative 2-by-2 minors, convolution multiplies these matrices, and the
2-by-2 Cauchy-Binet formula preserves the signs. Thus the law of any free
time interval, including a time-dependent sequence of drifts, is unimodal.
For a unimodal probability sequence q,
`sum |q(k+1)-q(k)|=2 max q`.

For any one-step probabilities uniformly bounded away from zero,

\[
 |p_-e^{-iz}+p_0+p_+e^{iz}|^2
 \le1-4p_0(p_++p_-)\sin^2(z/2).
\]

Fourier inversion therefore bounds the maximum n-step probability by
C/sqrt(n+1). Split a time interval into k almost equal subintervals and
differentiate their convolution once each. Including the finitely many
cases n<k directly gives, for any fixed k,

\[
 \|D_h^kK_h(s,u)\|_{\ell^1}
                 \le C_k(u-s+\Delta)^{-k/2}.      \tag{9}
\]

Here K_h is the **free** probability kernel and D_h on a kernel means a
spatial first difference divided by h. The notation is distinct from
the B3 sampling functional D_h(g), which always includes its argument.

For completeness the bound can be localized away from its start, without
assuming a discrete heat-kernel theorem. Exponentially tilt each one-step
law by exp(c*y), with |c*h|<=c_0. The normalized probabilities still have
uniformly positive entries and are log concave. Their product's
normalization satisfies

\[
 \prod_j\mathbb E e^{c\Delta Y_j}
             \le\exp\{M_\beta |c|(u-s)+C c^2(u-s)\},
 \qquad M_\beta=|\mu|+M.                         \tag{10}
\]

The constant C may depend on M_beta, c_0, and the fixed refinement
bounds, as well as D. In particular the bounded-ch remainder of the drift
term involving sinh(ch) is absorbed in C*c^2; C is not asserted to be a
diffusion-only constant.

Applying (9) to the tilted walk, a difference of the untilted walk is a
sum of a tilted difference and a factor (exp(-ch)-1)/h. Hence its weighted
l1 k-th difference is at most

\[
 C_k\{(u-s+\Delta)^{-k/2}+|c|^k\}
       e^{M_\beta |c|(u-s)+C c^2(u-s)}.
 \tag{11}
\]

For displacement at least d>0 choose the sign of c toward that tail and
`|c|=min(c_0/(2h),d/(4C(u-s)))`. For small enough u-s the exponent after
the tail factor exp(-|c|d) is bounded above by
`-c_1 min(d^2/(u-s),d/h)`. Equations (9)--(11) prove

\[
 \sup_h\sum_{j\ge0,\ j\Delta\le T}\Delta
 \sum_{|y|\ge d}|D_h^kK_h(0,j\Delta;y)|<\infty,
 \quad k\text{ fixed}.                          \tag{12}
\]

The same sums restricted to j Delta <= epsilon tend to zero uniformly
as epsilon -> 0 along sufficiently fine grids. To see the endpoint
directly, split at j Delta proportional to d*h. Below that time there is
an exp(-c*d/h) factor multiplying a fixed polynomial in 1/h and O(h)
total time; above it the bound is a polynomial in 1/(j Delta) times
exp(-c*d^2/(j Delta)), whose integral is finite and vanishes at zero.
At j=0 any fixed-order difference has support O(h), so its distant tail
is exactly zero for small h. This checks the small-time lattice corner.

### 3.2 The cutoff argument, with no time regularity of q_h

Choose a smooth cutoff chi equal to one on a neighborhood of
[eta,L-eta] and zero near both walls. Its derivative support is a fixed
positive distance d from every reset point. Extend active grid values by
zero outside the corridor and put phi_j=chi Q_j. Since chi vanishes on
the endpoint cells and their immediate neighbors, (6) gives the exact
whole-line identity

\[
 \phi_j=P^{\rm free}_{\beta_j}\phi_{j+1}
       +\Delta[\chi,A_{\beta_j}]Q_{j+1}.          \tag{13}
\]

The lower-event source is killed by chi. Expanding (13) back from the
smooth terminal vector chi*F uses free kernels. In a term
`K [chi,A] Q`, move the commutator to the kernel:

\[
 \sum_z Q_z\{A_\beta^*(\chi K)_z
                         -\chi_z A_\beta^*K_z\}. \tag{14}
\]

The diffusion part in braces is a sum of
`D*(second difference chi)*K` and products of first differences of chi
and K. The drift part is bounded by a constant times shifted |K|.
Consequently the absolute value after k start-position differences is
bounded by C*||Q||_infinity times the off-diagonal l1 norms of D_h^k K
and D_h^{k+1} K. Their time sum is uniformly bounded by (12). The terminal
term is bounded by the C^k norm of chi*F, since free convolution commutes
with spatial differences and is an l-infinity contraction.

Thus for k=1,2,3 (and k=4 when desired), uniformly in s<=t<=T,

\[
 \boxed{\sup_{y\text{ near }[\eta,L-\eta]}
                    |D_h^kQ_h(s,y;t)|\le C_{\eta,T,k}.} \tag{15}
\]

Only (7), smooth terminal active fields, bounded drift, and the reset gap
have been used. The lower-wall payoff may be an arbitrary bounded time
sequence in this argument. In particular, (15) does not assume that it
is Lipschitz, or use a full-gradient estimate that would itself require
such a property. The identical continuous cutoff argument gives the
corresponding derivatives of Q.

## 4. Time regularity at reset and release value matching

For full B3 support, the exact identity from the cohort note is

\[
 \partial_g D_h(g)u
 =\sum_k B_2((g-(k+1)h)/h)\frac{u_{k+1}-u_k}{h}.  \tag{16}
\]

Its weights are nonnegative and sum to one. Repeating the identity gives
the analogous B1-weighted second-difference formula. Thus (15) controls
the first and second gap derivatives of B3 sampling, without an 1/h loss.

Define R_h(s;t)=D_h(g_h(s))Q_h(s,.;t). Over one step, its change is the
sum of the change in gap (at most M Delta) and the change of Q. Within
the reset stencil (6) has no boundary source and
`Q_j-Q_{j+1}=Delta A_beta Q_{j+1}`. Equations (15)--(16) therefore give

\[
 |R_h(s+\Delta;t)-R_h(s;t)|\le C\Delta.           \tag{17}
\]

The same argument for
`Z_h(t,s)=partial_g D_h(g_h(s))Q_h(s,.;t)` uses the second-difference
sampling identity and the third spatial differences in (15), and gives

\[
 |Z_h(t,s)|\le C,\qquad
 |Z_h(t,s+\Delta)-Z_h(t,s)|\le C\Delta.           \tag{18}
\]

Constants may depend on the fixed T and gap, but not on the mesh.

Away from u=t-tau, (17) or smoothness of G makes (5) Lipschitz in its
event time. At the crossing, q_h(t-tau;t)=D_h(g_h(t))F, whereas the next
grid event gives G(Delta/2,b_h(t)). The B3 first moment is g and its
second central moment is h^2/3. Therefore

\[
 |D_h(g)F-F(g)|\le Ch^2,\qquad
 |G(\Delta/2,b)-G(0,b)|\le C\Delta.
\]

Using (3) and h^2<=Delta/lambda_- proves that the crossing difference is
also O(Delta). Thus

\[
 \boxed{|q_h(u+\Delta;t)-q_h(u;t)|\le C_T\Delta.} \tag{19}
\]

This is the needed uniform time regularity of the *entire future renewal
payoff*. No smooth pasting at firing has been inserted into the model.

## 5. Full backward gradient bound and its limit

Let U_h(s,t) be the first-cohort killed propagator and F_h^-(s,u) its
typed lower-exit CDF as a vector of starting active cells. First-exit
decomposition and exact discrete summation by parts give

\[
 Q_h(s;t)=U_h(s,t)F_t+q_h(t;t)F_h^-(s,t)
 -\sum_{u=s+\Delta}^{t-\Delta}
       [q_h(u+\Delta;t)-q_h(u;t)]F_h^-(s,u).       \tag{20}
\]

The cohort note proves

\[
 \|D_hU_h(s,u)\|_{\infty\to\infty}
                  \le C_T(u-s+\Delta)^{-1/2}.
\]

For the exit CDF its stopped-Dynkin identity has the linear harmonic
coordinate, a killed propagator, and the integral of a killed propagator
against beta. The half-cell endpoint correction has sup norm O(h^2), so
its adjacent spatial derivative is O(h), **not** an assumed zero. Hence

\[
 \|D_hF_h^-(s,u)\|_\infty
              \le C_T\{1+(u-s+\Delta)^{-1/2}\}.  \tag{21}
\]

Combining (19)--(21) gives

\[
 \boxed{\|D_hQ_h(s,\cdot;t)\|_\infty
                  \le C_T(t-s+\Delta)^{-1/2}.}   \tag{22}
\]

Interior first differences are meant in (22); no odd boundary extension
of a nonzero boundary value is asserted. The endpoint drift operator uses
half an interior first difference and obeys the same bound. The bound
allows the actual firing/escape terminal-value mismatches.

The spatial Holder bound of the cohort propagator, with any exponent
0<alpha<1, and (20) similarly give asymptotic equicontinuity of these
gradients for every positive elapsed time. The exit-CDF endpoint defect
adds only an O(h) uniform error. Its other time integrals have exponents
(1+alpha)/2<1 and are finite.

Full forward convergence starting at any converging interior point/time
implies uniform convergence of Q_h on compact interior starting sets.
This follows from the prescribed-boundary cohort result and at most
1+floor(T/tau) resets, or by the same finite-path induction used in the
forward theorem. Equicontinuous discrete gradients then converge to Q_y:
integrate a subsequential gradient limit between two interior points and
identify it with the derivative of the uniform value limit. Thus

\[
 D_hQ_h(s,y;t)\longrightarrow Q_y(s,y;t),\quad t>s,
 \qquad
 Z_h(t,s)\longrightarrow Z(t,s):=Q_y(s,g(s);t).   \tag{23}
\]

At reset points, (15), (18), and the smooth terminal F extend the latter
convergence uniformly in s in [0,t], including s=t. The start-time
equicontinuity comes from (18); zero elapsed time is controlled by the
interior cutoff, not a singular global estimate.

## 6. Exact differentiation of the whole finite chain

Let p_h(s) be the reference active sub-probability law, and let nu_h be
the reference measure of **release masses**, with an atom of mass equal
to the old first age bin at each release time. Its total mass is at most
N_T=1+floor(T/tau). The forward theorem gives

\[
 \nu_h\Rightarrow\nu,
 \qquad\nu(dr)=1_{\{r\ge\tau\}}j_0(r-\tau)\,dr.  \tag{24}
\]

The continuous density j_0 is bounded on fixed T by the full-renewal
Volterra proof. In particular nu has no deterministic-time atoms. We do
**not** assume a uniform bound on the numerical release density nu_h/Delta.

Let z_0 be an initial-boundary perturbation, w the boundary-velocity
perturbation, and z_h(t_j)=z_0+Delta sum_{ell<j}w_ell. Denote by A_h(t)
the expectation of the terminal field's direct partial derivative in b
with relative position/remaining time fixed. Define

\[
 K_h(t,t_j)=p_h(t_j)^T B_hQ_h(t_{j+1},\cdot;t),
 \qquad
 (\mathcal R_hz)(t)=\int_{[\tau,t]} Z_h(t,r)z(r)\,\nu_h(dr),
 \tag{25}
\]

where B_h=partial_beta A_beta is the **actual** centered drift operator,
including its endpoint stay derivative. Exact differentiation gives

\[
 \boxed{
 \delta m_h(t)=A_h(t)z_h(t)-Z_h(t,0)z_0
 -\sum_{t_j<t}\Delta K_h(t,t_j)w_j
 -(\mathcal R_hz_h)(t).}                         \tag{26}
\]

Proof: for the full transition products,
`delta pi_n=delta pi_0 P_0...P_{n-1}
 +sum_j pi_j (delta P_j)P_{j+1}...P_{n-1}`.
The active insertion is -Delta*w_j*B_h; the release insertion is the old
first age mass times `-z_h(t_{j+1})*partial_g B3`; the initial insertion
is `-z_0*partial_g B3`. Terminal fields give A_h z_h. Equation (26) is
therefore the derivative of the unmodified finite recurrence.

In particular, using the *reference* release measure in its insertion
does not freeze its dependence on the parameters. A perturbation changing
an earlier event or release probability is carried by an earlier insertion
and the full future Q. Differentiating a source measure a second time in
(26) would double count that path. Conversely, replacing Q by a single
killed-cohort value would omit later birth propagation and be wrong.

The continuous analogue, initially for bounded velocity directions, is

\[
 \delta m(t)=A(t)z(t)-Z(t,0)z_0
 -\int_0^t K(t,s)w(s)ds-(\mathcal Rz)(t),
 \quad
 K(t,s)=\mathbb E[1_{\rm active\ at\ s}Q_y(s,Y_s;t)].
 \tag{27}
\]

It follows either by the same first-variation identity on successive
excursions, or by applying the baseline backward value to the perturbed
process: drift contributes -w Q_y, each physical reset changes its
relative gap by -z(r), and the terminal field contributes its direct
partial derivative. The bounded reset-interior derivatives and the
integrable bound (22) justify localization at the walls and passage to
the limit. The continuum C1 theorem already establishes existence and
uniqueness of this derivative; (27) identifies its representation.
The estimates below extend (27) continuously from bounded directions,
which are dense in L2, to an L2 response operator. This does not silently
change the domain of the previously proved W1-infinity/C1 theorem. The
actual finite-parameter and fixed-ZOH directional forcings are bounded;
their existing C1 derivative satisfies this extended equation and is
identified by its unique L2 solution.

## 7. The two response operators converge in norm after the right embedding

Work on L2(0,T) and identify grid velocities with step functions. Let P_h
be cell averaging, Jw(t)=integral_0^t w(s)ds, and J_h w its left-grid
integral. Elementary estimates give

\[
 \|J_h-J\|_{L^2\to L^2}\le\Delta,
 \quad\|JP_h-J\|_{L^2\to C}\le2\sqrt\Delta.      \tag{28}
\]

J is compact L2->C: its unit ball is uniformly bounded and 1/2-Holder.
For kernel/operator comparisons an observation at physical t uses
`t_h=floor(t/Delta)*Delta` and the output is held constant on that time
cell. Thus every fixed-time limit below explicitly allows t_h -> t.
Boundary trajectories and their final tangents use linear interpolation.

### Drift insertion

From (22), K_h is dominated by C/sqrt(t-s), with the harmless cell-width
regularization on the nearest diagonal. For almost every t>s it converges
to K(t,s): the active law converges weakly and has no wall atoms, while
the backward gradients converge uniformly on every interior compact set.
Cut off a thin wall layer and use (22) to remove it.

Cut off also t-s<epsilon. The near-diagonal operator has L2 norm at most
C sqrt(epsilon+Delta), by the L1 convolution bound. Away from the diagonal,
bounded pointwise convergence gives joint L2 convergence of kernels,
hence Hilbert-Schmidt operator convergence. First refine h and then let
epsilon decrease. Consequently

\[
 \boxed{\|\mathcal K_h-\mathcal K\|_{L^2\to L^2}\to0,}
 \qquad\mathcal K\text{ is compact}.            \tag{29}
\]

### Reset insertion

By (18) and finite cumulative releases,

\[
 \|\mathcal R_h\|_{C\to L^2}\le C N_T\sqrt T.   \tag{30}
\]

For each fixed continuous z, (23)--(24) give pointwise convergence of
R_h z for every deterministic observation time. To handle its moving
cutoff t_h, first exclude an arbitrarily short fixed interval around t;
weak release-measure convergence bounds the excluded mass by the limiting
mass of that interval, which tends to zero because nu has no atom at t.
The reset-kernel convergence on the remaining interval is uniform by
(18), (23), and the converging observation horizon t_h. Uniform boundedness
then gives strong L2 convergence.
It is unnecessary to prove R_h->R in operator norm on all continuous
functions. Since J maps the L2 unit ball into a compact subset of C, a
finite epsilon-net and (30) upgrade that strong convergence to

\[
 \boxed{\|\mathcal R_hJP_h-\mathcal RJ\|_{L^2\to L^2}\to0.} \tag{31}
\]

The first term in the difference uses (28); the second is uniform on the
compact image of J. This is the step that uses finite release mass rather
than a fictitious uniformly bounded reset likelihood score. Also,
Z_h(t,0)->Z(t,0) and R_h applied to any fixed initial constant vector
converge strongly in L2, by (18), (23), and (30).

Direct-field expectations A_h and controller derivative coefficients are
uniformly bounded and converge in L1, hence in measure. Their
multiplication operators converge strongly on L2: first test a bounded
function using uniform boundedness and convergence in measure, then
approximate an arbitrary L2 function by bounded functions. Equivalently,
extract almost-everywhere converging subsequences and use uniqueness of
the resulting limit. No almost-everywhere assertion for the entire
original sequence is required. Such multipliers need
not converge in operator norm. When composed with any compact operator
(J, K, or R J), however, uniform boundedness plus a finite epsilon-net
gives operator-norm convergence. This distinction is retained below.

## 8. Close the actual feedback system, including all initial boundaries

Differentiate (4), using (26) in the finite scheme or (27) in the
continuum:

\[
 w=\mathscr F_b z+\mathscr F_m\delta m
               +\mathscr F_\vartheta\delta\vartheta
               +\mathscr F_x\delta x,
 \qquad z=z_0+Jw.                               \tag{32}
\]

For eight cells these are finite matrix-valued equations. Local moment
responses are diagonal by cell, while the allowed boundary links occur
in F_b. Substitution yields

\[
 w=\mathcal A w+f,
 \quad\mathcal A= M_{F_b}J+
 M_{F_m}\{M_AJ-\mathcal K-\mathcal RJ\},          \tag{33}
\]

with

\[
 f=F_bz_0+F_m\{Az_0-Z(\cdot,0)z_0
                         -\mathcal R(\text{constant }z_0)\}
                  +F_\vartheta\delta\vartheta+F_x\delta x.
 \tag{34}
\]

The actual discrete A_h uses J_h in its current-boundary terms and
R_h J P_h at release endpoints, precisely as in the code. Equations
(28)--(31), compactness, and the multiplier argument prove

\[
        \|\mathcal A_h-\mathcal A\|_{2\to2}\to0,
                      \qquad f_h\to f\text{ in }L^2.    \tag{35}
\]

This is not inferred from forward convergence alone. Every potentially
singular B3 insertion has been controlled in Sections 3--7.

The operator A is causal. Its drift kernel is bounded by C/sqrt(t-s);
the current-boundary terms have bounded Volterra kernels. For the reset
term use (24) and Fubini: the kernel of R J is

\[
 1_{s<t}\int_{\max(s,\tau)}^t
             Z(t,r)j_0(r-\tau)dr,
 \tag{36}
\]

which is bounded on the fixed horizon. Thus A is bounded by a scalar
Volterra convolution C_T(t-s)^(-1/2). The L1 norm of its n-th iterate is
at most

\[
 \frac{C_T^n\Gamma(1/2)^n T^{n/2}}{\Gamma(n/2+1)}.
 \tag{37}
\]

The sum over n is finite, so I-A has a bounded inverse for **every fixed
finite T**, with no sufficient-small-window restriction. Operator-norm
convergence in (35) implies that I-A_h has uniformly bounded inverses for
all sufficiently fine grids and their inverses converge in norm. The
finite scheme's explicit causal recurrence already makes each finite
inverse well defined; (35) supplies its missing uniform control.

Therefore, for every fixed parameter/input direction,

\[
 \boxed{w_h\to w\text{ in }L^2(0,T),\qquad
                 z_h\to z\text{ uniformly in physical time}.} \tag{38}
\]

An initial-boundary parameter direction gives
`z_0=span*sigmoid'(gamma)*delta_gamma`. Its initial B3 contribution and
all later reset-geometry contributions are included in (34). A fixed ZOH
amplitude direction is projected by the same physical-time partition at
every grid. Since these spaces are finite dimensional, directional
convergence on a basis is equivalent to convergence of their finite
gradient vectors for every smooth boundary-readout loss. Forward and
tangent convergence give the direct readout/offset gradients as well.

## 9. What this closes, and what remains separate

The proof closes a **mathematical derivative-consistency** gap for the
declared finite corridor, exact FIFO, interior B3 support, fixed finite
parameters, and release-compatible analytical fields. It includes repeated
reset births through a full backward continuation and applies to the
actual 76 hidden coordinates. Existing finite-difference and mesh
qualifications check algebra and implementation; they do not replace
Sections 3--8's uniform estimates.

The proof would need alteration for a release-incompatible field, a reset
gap approaching zero, state-dependent or learned delay, a horizon growing
with refinement, arbitrary L-infinity representative point sampling, or a
different discretization. It gives no promise that coarse-grid gradients
are accurate, that a finite numerical optimizer finds an optimum, or that
the architecture outperforms a transformer, SNN, or other recurrent model.

The previous negative controls that omit a reset-location term or a
changing birth-measure term remain necessary warnings. Equation (26)
avoids those omissions through the full transition-product identity; it
does not justify dropping either physical effect.
