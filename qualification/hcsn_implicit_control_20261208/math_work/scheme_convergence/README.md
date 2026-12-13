# Forward weak convergence of the actual temporal QVI scheme

## Result and fixed object

This note analyzes the exact-arithmetic `qvi` full-law recurrence in
`../qvi_temporal_network/neuron.py`: centered finite-volume spatial
transport, endpoint absorption at rate \(2D/h^2\), a deterministic age
shift, cubic B-spline release at the **new** moving frame, and explicit
boundary Euler update. It does not substitute an upwind scheme, an Erlang
age ODE, or a different reset rule.

For a fixed finite physical corridor, fixed finite horizon, and fixed
finite learned parameters, the scheme converges to the previously proved
unique continuous corridor law and boundary-feedback solution when space
and time are refined as specified below. The conclusion is uniform
boundary convergence, weak convergence of the phase/position process, and
time-integrated convergence of the two controller observations. For the
actual all-active reset initialization, marginal laws converge weakly at
each deterministic time. Consequently the boundary readout features,
logits, and smooth finite-sample losses converge.

There is no convergence-rate or hidden-parameter-adjoint claim. The theorem
is in exact arithmetic; fixed FP32 arithmetic is not asserted to converge
under unlimited refinement. The source-matched numerical qualification is
a separate finite-precision result.

## 1. Refinement, input, parameters, and initial law

Keep \(L,\tau,\mu,\sigma\), the boundary interval, all network
parameters, and the physical horizon \(T\) fixed, with
\(\sigma,L,\tau,T>0\). The drift \(\mu\) may be negative.
Choose

\[
 h_n=L/N_n\downarrow0,\qquad
 \Delta_n=\tau/m_n\downarrow0,\qquad
 \Delta_n/h_n^2\longrightarrow\lambda\in(0,1/(3D)),
 \quad D=\sigma^2/2,
 \tag{1}
\]

with integer \(N_n,m_n\). The actual nested refinement is

\[
 h_n=.05/2^n,\qquad \Delta_n=.0125/4^n,\qquad m_n=8\,4^n,
 \quad L=2,\quad\tau=.1,
\]

so \(\lambda=5\) and \(3D\lambda=.46875<1\). For sufficiently fine
grids, centered rates are nonnegative, the absorbing-endpoint CFL is below
one, the boundary Euler step is a convex combination, and the full reset
spline lies inside the grid. The currently qualified coarse grid already
has these properties. All buffers are rebuilt on each grid; only learned
parameters are copied.

Let the fixed deterministic input \(x(t)\) be bounded and piecewise
continuous on the horizon; an observed external sequence is treated as
given, not coupled to the auxiliary Brownian noise.
Use piecewise constant sampled inputs \(x_n\) with
\(\|x_n-x\|_{L^1(0,T)}\to0\) and a common bound. Repeating each
original input sample four times when quartering \(\Delta\) preserves
the original physical input schedule. Keeping 80 steps while reducing
\(\Delta\) would change the problem and is outside this theorem.

The actual initialization is all-active B3 deposition near physical reset
\(a\), with the learned initial boundary fixed across grids. It converges
to \(\delta_a\). More generally, allow weakly convergent legal initial
phase laws, with no limiting active mass on either wall and no unresolved
age-zero mass. Initial age bins represent their scheduled release times at
bin upper endpoints. Initial escaped mass is retained. Atomic initial ages
are allowed, subject to the fixed-time caveat in Section 8.

The physical corridor and reset satisfy
\(L>B_+-B_-\) and \(B_+<a<B_-+L\). These are the conditions of the
continuous finite-corridor uniqueness theorem in
`../feedback_wellposedness/FINITE_CORRIDOR.md`.

## 2. Exact probabilistic interpretation of each numerical step

Once its deterministic law and boundary sequence are computed, each cell's
law update is the forward equation of a time-inhomogeneous discrete Markov
chain. Active relative positions are
\(y_k=(k+1/2)h\). At step \(j\), write

\[
 v_j=(b_{j+1}-b_j)/\Delta,
 \qquad \beta_j=\mu-v_j,
 \qquad |v_j|\leq M=\alpha(B_+-B_-).
\]

An interior cell moves right or left by \(h\) with probabilities

\[
 \Delta a_+=\Delta(D/h^2+\beta_j/(2h)),\qquad
 \Delta a_-=\Delta(D/h^2-\beta_j/(2h)),
\]

and otherwise stays. At the first cell, only the right move remains and a
probability \(\Delta q_h\), \(q_h=2D/h^2\), enters refractory at the
end of the step. At the last cell, only the left move remains and the same
probability enters escape. Stay probabilities include these outgoing
terms. This is exactly the row interpretation of the code's conservative
flux divergence.

For the purpose of defining the active excursion's exit position, its
absorbing step lands at the new-frame physical endpoint
\(b_{j+1}\) or \(b_{j+1}+L\). These auxiliary coordinates do not alter
the code's age or escape update.

An event at \(t_{j+1}\) enters age index \(m-1\). It shifts once each
step and is released at \(t_{j+1}+m\Delta=t_{j+1}+\tau\). Thus the
queue has an **exact deterministic delay in its grid event clock**. It is
not the semidiscrete age-compartment ODE's Erlang residence time.

For weak-law comparison all grids are embedded in the same phase space:
the disjoint union of active physical position in
\([B_-,B_++L]\), refractory remaining time in \([0,\tau]\), and one
escape state. Phase tags distinguish the components. Age bin \(j\) is
embedded at its scheduled remaining time \((j+1)\Delta\); its midpoint
field sampling is handled separately in Section 7. Active positions are
linearly interpolated within each step, age remaining time decreases
linearly, and phase changes occur at the grid transition endpoint. This
gives a common càdlàg path space with continuous active segments and
well-defined phase jumps.

The active component includes its closed spatial endpoints as possible
**left limits** at a firing or escape jump; the age component likewise
includes zero as a left limit at release and \(\tau\) at entry. Omitting
these endpoints would not give the asserted càdlàg state space. At actual
fixed positive times the limiting active law has no boundary atom; including
the endpoints for path topology does not introduce residence at a wall.

Release is deposited at \(b_{j+1}+y_k\), with weights
\(B_3((a-b_{j+1}-y_k)/h)\). These weights are nonnegative, sum to one,
have physical mean \(a\), and are supported within \(2h\) of \(a\).
The vanishing support, rather than a heuristic reset interpolation, will
give release-kernel convergence to the fixed point \(a\).

## 3. Interior consistency and the nonuniform endpoint defect

In the interior, use the physical coordinate \(X_j=b_j+y_{K_j}\).
Its conditional increment satisfies exactly

\[
 \mathbb E[\Delta X_j\mid\mathcal F_j]=\mu\Delta,
 \qquad
 \operatorname{Var}(\Delta X_j\mid\mathcal F_j)
       =2D\Delta-\beta_j^2\Delta^2.
 \tag{2}
\]

This cancellation is why the scheme must use \(\mu-v_j\) in its
moving-coordinate rates. Convergence of \(v_j\) itself is not needed.

At the left endpoint cell, a kill moves relative position by \(-h/2\).
Consequently

\[
 \mathbb E[\Delta y_j\mid\mathcal F_j]=\beta_j\Delta/2,
 \quad
 \mathbb E[(\Delta y_j)^2\mid\mathcal F_j]
                =(3D/2+\beta_jh/2)\Delta.
 \tag{3}
\]

At the right endpoint the first expression is unchanged and the last
\(\beta_jh/2\) term changes sign. The physical conditional drift there
is \((\mu+v_j)/2\), not \(\mu\). The leading second-moment rate is
\(3D/2\), not \(2D\).

Therefore **uniform pointwise generator consistency at the endpoint cells
would be a false claim**. No source change is required to repair a
nonvanishing boundary displacement, however: the integrated contribution
of these endpoint defects vanishes, by the next exact identity.

## 4. Endpoint occupation vanishes at order h squared

Consider one active cohort, stopped at its first lower or upper exit. Let
\(E_j\) indicate that it is still active in either endpoint cell at the
start of step \(j\). Each such step kills it with the same conditional
probability \(q_h\Delta\). The cohort can be killed only once, so

\[
 q_h\,\mathbb E\left[\Delta\sum_{j<t/\Delta}E_j\right]
      =\mathbb P(\text{cohort exits by }t)\leq1.
\]

In particular,

\[
 \boxed{\mathbb E\left[\Delta\sum_j E_j\right]
                \leq h^2/(2D).}
 \tag{4}
\]

The bound is uniform in the prescribed boundary sequence, its bounded
velocities, the cohort's interior starting point, and the finite horizon.
It remains valid when the horizon censors an excursion. It needs no
density estimate or assumed pointwise boundary regularity.

Let \(V=|\mu|+M\). The total expected absolute drift correction from
(3) is at most \(Vh^2/(4D)\). The predictable quadratic-variation
correction is bounded in expectation by a constant times
\(h^2+T\Delta\). Thus the pointwise endpoint defect cannot survive in
the limiting active martingale characteristics.

## 5. A prescribed-wall killed-cohort convergence lemma

Suppose deterministic piecewise linear walls \(b_n\) obey the common
box and speed bounds and converge uniformly to \(b\) on a finite
horizon. Suppose grid cohort birth times and physical starting positions
converge to \((s,z)\), with \(z\) strictly inside the limiting corridor.
Then the numerical killed active excursion, its exit time, and its exit
side converge jointly in law to the Brownian excursion killed at the first
exit from \((b(t),b(t)+L)\).

### 5.1 Auxiliary continuation and checked martingale CLT

Continue a killed numerical physical trajectory **only in the proof**
after its first exit using independent increments
\(\mu\Delta+\sigma\sqrt\Delta\,\xi_j\), where
\(\xi_j=\pm1\) with equal probability. This artificial continuation
does not feed the numerical law, controller, refractory queue, or escape
state.

Before the kill, subtract each conditional mean from the actual physical
increment; afterwards subtract \(\mu\Delta\). This gives a martingale
array \(M_n\). Its jumps are bounded by

\[
 \max\{h_n+V\Delta_n,\,\sigma\sqrt{\Delta_n}\}\longrightarrow0.
\]

Equations (2)–(4) show that its predictable quadratic variation converges
uniformly in probability on compact intervals to \(\sigma^2t\). Its
accumulated mean differs from \(\mu t\) by a term tending to zero in
expected uniform norm, plus vanishing grid interpolation error.

We use Rebolledo's original bounded-jump martingale convergence proposition
(Section II, Proposition 1): vanishing uniform jumps and convergence of
the predictable bracket to a deterministic continuous increasing function
give functional convergence to the corresponding continuous Gaussian
martingale. The assumptions have been verified above, rather than inferred
from the phrase “Markov-chain approximation.” Source:
[Rebolledo, 1980, publisher PDF](https://link.springer.com/content/pdf/10.1007/BF00587353.pdf).

It follows that the linearly interpolated auxiliary physical path converges
to \(z+\mu t+\sigma W_t\). The martingale theorem applies to the
step process first; interpolation changes it by at most its largest jump
and a vanishing drift step. The limit is continuous.

### 5.2 Why the actual grid exit is the first hit of this path

Linearly interpolate \(b_n\) and the auxiliary physical position over
each grid step. Before an absorbing transition, the relative endpoints
are positive interior centers, so the entire linear segment remains
inside the corridor. On an absorbing transition, the segment first reaches
relative coordinate zero or \(L\) exactly at its end. Hence the actual
numerical exit time is precisely the first boundary hit of this
interpolated path, not an unrelated exponential killing clock.

The limit Brownian path has the required crossing regularity. At a first
hit of a Lipschitz wall, the strong Markov property gives fresh Brownian
increments. A path starting at zero cannot stay on one side of a line of
finite slope for any positive interval: its reflected-Gaussian survival
probability is zero. A Lipschitz boundary is trapped between two such
lines. Thus the Brownian path crosses outside the appropriate corridor
side immediately after first contact, almost surely.

For such a path, first exit is a continuous functional of the path and
walls under uniform convergence: before \(T_{\rm exit}-\epsilon\)
there is a strictly positive interior margin, while some time before
\(T_{\rm exit}+\epsilon\) is strictly outside. These two facts bound
the approximating first exit from below and above. The two exit locations
are separated by \(L>0\), so the exit side is eventually the same.
This proves the joint exit-time/side conclusion. There is no deterministic
positive-time exit atom; an exit exactly at a fixed time would require
the nondegenerate Brownian position to equal a deterministic endpoint.

## 6. Deterministic delay and reset preserve the prescribed-wall limit

Every discrete lower event is followed by release exactly \(\tau\)
later in its grid event clock. Its B3 release position differs from \(a\)
by at most \(2h\). Thus convergence of one event time implies convergence
of the next birth time and position. The reset is uniformly separated from
both walls, so the killed-cohort lemma applies to the next excursion.
An upper exit simply enters the absorbing escape state in both models.

The number of lower events by \(T\) is bounded pathwise, uniformly in
the grid, by \(1+\lfloor T/\tau\rfloor\). Hence finitely many cohort
arguments suffice on a finite horizon. There is no unbounded sequence of
instantaneous resets hidden in the limit. Positive reset gap gives each
limiting active excursion a strictly positive duration almost surely;
distinct phase jumps do not merge.

For clarity, the killed-cohort convergence holds along every sequence of
birth times and interior starting positions converging to an admissible
limit. Together with compactness of the reset domain, this gives the
uniform-on-compact conditional-kernel convergence needed for induction
over random birth times. One can see this by contradiction: a failing
uniform sequence would have a convergent subsequence of birth data, to
which Section 5 applies. Integrating these kernels against the converging
preceding-excursion law then proves the next joint law. This checks the
random-start issue rather than treating all releases as fixed times.

The finite collection of converging continuous active segments and
converging phase-jump times can be glued with time changes aligning those
jumps. It gives weak convergence of the full phase/position path in the
usual Skorokhod sense, at horizons without deterministic terminal phase
jumps. Uniform tightness follows from the same bounded-bracket active
estimates, the uniform finite event count, deterministic refractory
segments, compact pre-exit coordinates, and the positive-gap limiting
excursions. General initial laws are handled by integrating the initial
cohort kernel; limiting mass on the walls is excluded as stated.

More explicitly, let \(\gamma_*\) be the minimum reset distance from
either wall. Conditional second moments of auxiliary increments are at
most a fixed constant times \(\Delta\), and conditional drifts are
uniformly bounded. Starting within \(2h\) of \(a\), a new excursion
cannot exit in time \(\eta\) unless its martingale moves a fixed fraction
of \(\gamma_*\), when \(h,\eta\) are small. The maximal martingale
inequality bounds that probability by
\(C(\eta+\Delta)/\gamma_*^2\), uniformly over admissible walls.
A union bound over the uniformly finite number of excursions excludes
coalescing release/hit jumps in probability. For a general initial active
law, first localize away from the endpoints; the omitted initial mass
tends to zero because the limiting law has no endpoint atom. This supplies
the short-excursion estimate used in the tightness statement.

## 7. Matching the code's sampled observables and age convention

At grid time, age bin \(j\) is scheduled to release after
\((j+1)\Delta\). The code samples the analytic age field at
\((j+1/2)\Delta\). These are not exactly the same remaining time.
Within that step, the true scheduled remaining time decreases linearly
from \((j+1)\Delta\) to \(j\Delta\), so the midpoint sampling
discrepancy is at most \(\Delta/2\). Because age C/R derivatives are
bounded on their compact domain, the resulting observation error tends
to zero uniformly. This is a quadrature consistency argument, not a claim
that midpoint samples are exact finite-queue Bellman values.

For active states, the analytical fields sampled by the code equal their
values at physical positions \(b_j+y_k\). Relative-coordinate Call
depends only on \(y_k\); risk amplitude retains the current boundary
dependence. The linear interpolation of an active physical trajectory
moves by at most \(h+M\Delta\) within a step. Replacing this by the
left-end field used by the controller changes its active observation by
\(O(h+\Delta)\), using bounded field derivatives on the fixed corridor.

Both fields are bounded on that corridor. Along a limiting sample path,
the phase observation is continuous except at finitely many phase
transitions; firing can create an observable jump and must not be ignored.
For the QVI fields, release itself matches the active value at \(a\).
The converging segment paths and jump times imply convergence in time
integral of the observations. Boundedness then permits integration over
probability. Therefore the actual left-step controller moments satisfy

\[
 \|m_{C,n}-m_C[b]\|_{L^1(0,T)}
 +\|m_{R,n}-m_R[b]\|_{L^1(0,T)}\longrightarrow0
 \tag{5}
\]

for every prescribed-wall sequence \(b_n\to b\). Weak marginal law
convergence alone would not justify applying an arbitrary discontinuous
phase observable at every time; the finite-jump/time-integration argument
is the additional step used here.

## 8. Identify the nonlinear feedback limit

For each grid, the exact code has \(b_n\in[B_-,B_+]\) and
\(|\dot b_n|\leq M\) under its linear interpolation. These
deterministic paths are uniformly compact on \([0,T]\). Take any
uniformly converging subsequence, with limit \(b\).

Its numerical laws are the prescribed-wall chains for these very paths;
the relation \(v_j=(b_{j+1}-b_j)/\Delta\) is exact. Sections 5–7
therefore identify their law limit and give (5), even if the velocities
themselves do not converge pointwise.

The boundary update obeys the integral identity

\[
 b_n(t)=b_n(0)+\int_0^t
 F\big(x_n(s),b_n^{\rm left}(s),m_n^{\rm left}(s)\big)\,ds,
 \tag{6}
\]

with the harmless final-step interpolation convention. The controller is
Lipschitz in these arguments for fixed finite parameters, and
\(\|b_n^{\rm left}-b_n\|_\infty\leq M\Delta_n\). Input convergence,
(5), and uniform wall convergence let (6) pass to the limit:

\[
 b(t)=b(0)+\int_0^tF(x(s),b(s),m[b](s))\,ds.
\]

This is exactly the continuous finite-corridor feedback equation whose
unique global law was proved in `../feedback_wellposedness/`. Every
converging subsequence has that same limit. Compactness of the walls then
gives convergence of the entire wall sequence, and the prescribed-wall
lemma gives the entire law sequence. No finite-grid numerical experiment
is used to establish uniqueness or this limiting identification.

For the actual initialization (all active near \(a\), no initial age
atoms), all firing and subsequent release times have no deterministic
atoms. Thus the full marginal phase/position law converges weakly at every
fixed deterministic time. With general atomic initial ages, a deterministic
initial release time is a phase discontinuity; marginal convergence at
exactly that time requires a one-sided/aligned-time convention. The
time-integrated conclusion (5) and boundary convergence hold without that
extra convention. This distinction avoids a false all-times statement.

Finite event counts and converging event times also give weak convergence
of the firing and escape measures against continuous time test functions,
and convergence of expected cumulative counts at continuity times. This
does not assert pointwise convergence of numerical firing-rate densities,
nor strong density convergence of the active law. The probability arrays
are compared as embedded measures, not as Euclidean vectors of different
dimensions.

## 9. Readout, loss, and the sensitivity boundary

Uniform convergence of \(b_n\) gives convergence of the upper-boundary
terminal feature and of the discrete time-average feature to its
continuous time average. The fixed linear head and bias then give logit
convergence. Cross entropy and other smooth finite-sample losses converge.
Argmax classification is eventually unchanged when the limiting winning
logit has a strictly positive margin; ties receive no such guarantee.

The proof can be made uniform on a compact finite-parameter set with a
common input bound and the same initial-law construction. All estimates
above then have common constants, and any allegedly nonconvergent sequence
of parameters has a convergent subsequence. The same limit-identification
argument, now with those converging parameters, gives a contradiction.
The continuous model's parameter continuity follows by the corresponding
prescribed-wall/finite-excursion argument and uniqueness. This compact-set
statement is about forward outputs, not their derivatives.

Some sensitivities do follow directly:

- The linear readout and output-bias Jacobians converge because the
  features converge and these parameters do not feed back into the law.
  Their cross-entropy gradients also converge by the chain rule at fixed
  remaining parameters.
- Finite-perturbation or fixed-step central-difference responses of hidden
  parameters converge to the corresponding continuous-model secants,
  when both parameter points remain in the stated compact domain.

Hidden-parameter, initial-boundary, and input **infinitesimal** adjoints
require more. Pointwise or even uniform forward convergence does not imply
derivative convergence: \(\epsilon\sin(\theta/\epsilon)\to0\)
uniformly while its derivative need not converge. Here spline derivatives
scale as \(h^{-1}\) and \(h^{-2}\), and absorbing rates as \(h^{-2}\).
Finite-grid C2 regularity and a passed finite-grid BP check do not provide
the missing uniform sensitivity estimates. Continuous boundary-shape
derivatives, delayed flux sensitivities, and their stable numerical
approximation remain to be proved before claiming full adjoint convergence.

## 10. What this closes and what it leaves open

The forward theorem closes the fixed-weight, finite-horizon,
fixed-corridor **mathematical** scheme-to-continuum consistency question
for the actual recurrence. In particular, it checks half-cell absorption,
physical-coordinate drift cancellation, exit-side continuity, exact grid
delay, vanishing reset support, age quadrature, bounded moment continuity,
input refinement, and nonlinear feedback identification.

It does not provide an error rate, justify taking a fixed FP32 mesh to
zero indefinitely, remove the finite physical cap, prove continuum hidden
BP convergence, or establish task or training-compute superiority. The
continuous fields remain local frozen-QVI observations; this forward
convergence theorem is not a global coupled optimal-control result.
