# Inverse-force regression editing of HCSNQ001

This note derives v2 of [`PROTOCOL.json`](PROTOCOL.json) for the existing
8-cell, 40-active-site, 8-age-slot probability law. It does not change the primal
law or claim that inverse dynamics or regression editing is new mathematics.
The source is [`hcsn_qvi.rs`](../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs).
Finite-grid invariants and observation bounds are derived in
[`CONTINUUM_AND_TRAINABILITY.md`](../qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md).
The earlier [`FULL_FEEDBACK_ADJOINT.md` at `c3a090dc05ece8a6c821cd9fc39fd489ec33d38b`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/mathematics/fv_adjoint/FULL_FEEDBACK_ADJOINT.md)
already develops a continuous full-feedback gradient limit, conditional on its
well-posedness and forward/cohort convergence prerequisites. The present
finite-grid argument does not independently re-prove that dependency chain.

## 1. Fixed head and global target

Write `s_i=2(b_i-LOW)/SPAN-1`. The head reads four upper boundary means followed
by four final values:

\[
f=(\overline{s_4},\ldots,\overline{s_7},s_{4,N},\ldots,s_{7,N}),
\qquad\ell=W^Tf+a,\quad W\in\mathbb R^{8\times10}.
\]

The head, lower-cell coefficients and all initial boundaries remain fixed.
Each upper drive has eight effective coefficients: bias, self, four lower
boundaries, positive Call gain and positive Risk gain. Its design row is

\[
X_i(m,b)=(1,s_i,s_0,s_1,s_2,s_3,-C_i(m,b),R_i(m,b)).
\]

The minus sign belongs to the Call feature. Version 2 uses the exact negative
CE derivative with respect to logits. For a label and current logits, define

\[
p=\operatorname{softmax}(\ell),\quad r=e_y-p,\quad A=WW^T,\quad
d=(A+\lambda_f I)^{-1}Wr,\quad\lambda_f=1.
\]

The solve uniquely minimizes `||W^T d-r||^2+lambda_f||d||^2`, including for
rank-deficient W. Let `k=min(1,.02/||d||_infinity)` and `delta_f=k*d`, with k=1
when d=0. The entire vector is scaled, preserving its direction. For a target
trajectory scale s in `{1,.5,.25,.125}`, the final feature perturbation is
`alpha*d`, with `alpha=s*k` in `(0,1]`.

### Head descent guarantee for the v2 exact feature target

Let `L_f(f)=CE(W^T f+a,y)`. Its gradient is `g=W(p-e_y)=-(A+lambda_f I)d`.
For any probability vector p, the softmax covariance
`S(p)=diag(p)-p p^T` obeys `0<=S(p)<=.5 I`: its row-i Gershgorin upper bound is
`2 p_i(1-p_i)<=.5`. Consequently, globally in feature space,

\[
\nabla_f^2 L_f=W S(p)W^T\preceq\tfrac12 A.
\]

The integral Taylor formula therefore gives, for every `0<alpha<=1`,

\[
\begin{aligned}
L_f(f+\alpha d)-L_f(f)
&\le \alpha g^Td+\tfrac{\alpha^2}{4}d^TAd\\
&=-\alpha\big[(1-\alpha/4)d^TAd+\lambda_f\|d\|_2^2\big]\le0.
\end{aligned}
\]

This is a finite-step guarantee, not only a negative directional derivative.
It is strict when d is nonzero. Proposition 1 below shows that a feasible exact
forced trajectory realizes precisely this feature target, so its fixed-head
CE inherits the guarantee. An infeasible target is still rejected. Regression
does not usually reproduce the forced path exactly, so the resulting free
rollout still requires the original fit-quality acceptance gate.

The displayed guarantee is in exact arithmetic. If the computed solve has
residual `e=(A+lambda_f I)d-Wr`, the same bound contains the additional term
`+alpha e^T d`; an absolute upper correction is
`alpha ||e||_2 ||d||_2`. The registered linear-system residual check assesses
this numerical issue; finite precision is not silently assumed exact.

This is an analytic CE derivative at the output and a preconditioned feature
descent step. It requires no body BP, JVP or VJP, but the full procedure is not
derivative-free. Labels, the fixed head and logits supply global credit
information.

### Why the unexecuted v1 margin target was replaced

Version 1 used `r=rho(e_y-1/10)` with the positive margin deficit rho. Positive
ridge alone does not make that direction decrease CE. Writing
`P=W^T(A+lambda_f I)^-1 W`, its CE directional derivative is
`(p-e_y)^T P(e_y-1/10) rho`, whose sign is not fixed. A rank-one head direction
`(.1,1,-.1,...,-.1)`, label zero, and softmax concentrated on class one give a
positive derivative: the two scalar factors are approximately .9 and .07.
The [v1 protocol](preexec_v1/PROTOCOL.json),
[v1 solver](preexec_v1/force_solver.py) and [snapshot](preexec_v1/SNAPSHOT.json)
are retained as unexecuted predecessors; the amendment is documented in
[PROTOCOL_HISTORY.md](PROTOCOL_HISTORY.md). The v2 change was
made after this analytic counterexample and before any inverse-force or
upper-32 baseline execution, not after observing task results. Other protocol choices
remain unchanged.

## 2. Exact mean and terminal interpolation

For the same N=80 post-step observations used by the head, define

\[
u_n=n/N,\quad\bar u=(N+1)/(2N),\quad
a_N=\overline{u(1-u)}=(N^2-1)/(6N^2),
\]

\[
\phi_n=u_n(1-u_n)/a_N,\qquad\psi_n=u_n-\bar u\phi_n.
\]

Set `phi_0=psi_0=0`. For each upper cell and registered scale s, prescribe

\[
\delta s_n=s(\Delta f_{\rm mean}\phi_n+\Delta f_{\rm final}\psi_n),\qquad
b_n^*=b_n^{\rm current}+\tfrac{SPAN}{2}\delta s_n.
\]

**Proposition 1.** Initial boundaries are unchanged; normalized time means and
final values change by exactly their respective scaled feature targets.

**Proof.** `mean(phi)=1`, `mean(psi)=0`, `phi_N=0`, `psi_N=1`; both initial
values are zero. Substitution proves all claims. Matching the primal post-step
averaging convention is essential. For N=80, `a_N=.166640625` and
`mean(u)=.50625`. ∎

A small feature cap does not imply dynamic reachability. Near a reachable-set
edge, a small adverse perturbation can violate the inverse-sigmoid condition.

## 3. Inverse drive and the original forced law

The original boundary equations are

\[
v_n=\lambda[LOW+SPAN\,\sigma(d_n)-b_n],\qquad b_{n+1}=b_n+dt\,v_n,
\]

with `lambda=1.5`, `SPAN=.4`, `dt=.0125`. Given consecutive forced boundaries,

\[
v_n^*=(b_{n+1}^*-b_n^*)/dt,\qquad
z_n^*=(b_n^*+v_n^*/\lambda-LOW)/SPAN,\qquad
d_n^*=\log z_n^*-\log(1-z_n^*).
\]

A finite inverse drive exists exactly when `0<z_n^*<1`. The protocol also
requires finite values, boundaries in the original interval and `abs(v)<=.6`.
It rejects rather than clips invalid targets. Inside that interval, the inverse
condition already implies the velocity bound in exact arithmetic, but checking
both gives explicit failure evidence.

Use the **original** `law_step` with these upper velocities. Its drift is
`MU-v`, its queue shifts exactly one slot, its reset uses the **new** boundary
frame, and upper escape stays in its ledger. Design rows use observations of
the **forced pre-step law**. Old free-trace observations describe another state.

Lower velocities come from the current free trace. Their states are preserved
by induction: initial states and parameters agree; lower drives read only their
own state and external inputs; each cell's law uses only its own velocity.
There is no upper-to-lower feedback in this model.

## 4. Constrained linear regression and exact reproduction

On a feasible forced path, X is fixed and `d=Xc` is exactly linear in the eight
effective coefficients. Stack the 256*80 rows for each upper cell. Let D contain
positive RMS column scales s_j, floored at 1e-8, with intercept scale one:

\[
D=\operatorname{diag}(s_j),\quad Z=XD^{-1},\quad
\beta=Dc,\quad\beta_0=Dc_{\rm raw}.
\]

The frozen objective, with M rows and lambda_d=1, is

\[
\min_\beta M^{-1}\|Z\beta-y\|_2^2+\lambda_d\|\beta-\beta_0\|_2^2,
\quad\beta_6\ge s_6g_{\min},\quad\beta_7\ge s_7g_{\min},\quad g_{\min}=10^{-8}.
\]

The anchor remains the original raw checkpoint across rounds. This is ridge in
standardized coefficient coordinates; physical-coordinate ridge would require
D^-2 in beta coordinates.

`H=Z^TZ/M+lambda_d I` is positive definite. Enumerate the four active sets of
the two lower bounds, fix active coordinates at their bounds and solve the free
system. Validity requires primal feasibility, zero free stationarity residual,
and nonnegative active components of `H beta-rhs`. These KKT conditions give the
unique global minimizer. Unconstrained fitting followed by gain clipping would
generally solve a different problem.

Convert the positive fitted gains back with stable inverse softplus. Mutable
raw indices are `24..28`, `36..44`, and `48..68`; the other 134 parameters stay
unchanged.

**Proposition 2.** Exact satisfaction of all collocation equations implies that
free rollout of the fitted model reproduces the forced paths on those inputs.

**Proof.** Initial laws and boundaries agree. If states agree at step n, upper
design rows equal the collocation rows, so exact fitting gives the prescribed
drive and its inverse gives the prescribed velocity. Lower states agree by
the preceding induction. The same law transition gives equal next states. ∎

Positive ridge, shared coefficients across inputs and time, and gain constraints
generally prevent exact fitting. This is a consistency statement, not arbitrary
trajectory representability. A fresh **unforced** rollout evaluates candidates;
forced-path CE and regression residual do not replace acceptance evaluation.

## 5. Finite-horizon residual-to-logit bound

Consider one fitted candidate and one input, with finite admissible free and
forced paths. A star denotes the forced path; drives on both paths use the same
fitted coefficients. With m comprising active, age and escaped mass, define

\[
B_n=\max_i|b_{i,n}-b^*_{i,n}|,\quad
M_n=\max_i\|m_{i,n}-m^*_{i,n}\|_1,\quad
E_n=\max_i|X_i(m^*_{i,n},b^*_{i,n})c_i-d^*_{i,n}|.
\]

Maxima run over upper cells. Lower contributions cancel because their paths
agree. Valid uniform constants on the original corridor are

\[
L_b=\max_i(5|c_{{\rm self},i}|+.440516g_{C,i}+2.772062g_{R,i}),\qquad
L_m=\max_i(g_{C,i}+.536950g_{R,i}).
\]

Boundary-derivative bounds are derived in the linked finite-grid note. Active
normalized Call is at most one; age Call has absolute value at most
`(2 max(abs(I))+C(.65))/C(2)=.85923945295`. Risk coefficients are at most
`(1-exp(-.05))/(1-exp(-.05)*psi(.25))=.53694975768`; escape has zero coefficient.
Hence total drive discrepancy is at most `L_b B_n+L_m M_n+E_n`.

Here the unnormalized shape is
`C(y)=Q/(R*kappa)*(kappa*y+expm1(-kappa*y))`,
`I(b)=Q/R*(b+SIGMA^2*kappa/(2R))`, and
`psi(y)=exp(-kappa*y)*(2-exp(-kappa*y))`, with `kappa=.9442719099991592`.
The normalized observation C_i divides the appropriate active/age values by
`C(2)=2.202407518044487`.

Let `c_n=30 max_i a^*_{i,0,n}`, forced age-zero release mass times 30, and set

\[
\alpha=.98125+.001875L_b,\quad\beta=.001875L_m,\qquad
u_b=1.5+.15L_b,\quad u_m=.15L_m.
\]

**Proposition 3.** With B_0=M_0=0, finite differences obey

\[
\binom{B_{n+1}}{M_{n+1}}\le A_n\binom{B_n}{M_n}+q_nE_n,
\quad A_n=\begin{pmatrix}
\alpha&\beta\\ .25u_b+c_n\alpha&1+.25u_m+c_n\beta
\end{pmatrix},\qquad
q_n=\binom{.001875}{.0375+.001875c_n}.
\]

**Proof.** Logistic is 1/4-Lipschitz. Subtracting boundary equations gives
`B_next<=(1-lambda dt)B+lambda dt SPAN/4*(L_b B+L_m M+E)` and
`abs(delta_v)<=u_b B+u_m M+.15 E`.

For fixed velocity and next boundary, the full probability transition is
column-stochastic, hence contracts signed mass in l1. Split the next-law
difference into this transition applied to m-m*, plus the difference between
the two transition matrices applied to m*. Active coefficients are affine in
velocity with derivative column norm at most dt/h. The B3 deposit is globally
3/(2h)-Lipschitz in l1, including support knots, and multiplies forced released
mass. Consequently

\[
M_{n+1}\le M_n+.25|\delta v_n|+c_nB_{n+1}.
\]

Substitution proves the recurrence. This bounds finite differences, rather
than only an infinitesimal tangent. ∎

It follows that

\[
\binom{B_N}{M_N}\le
\sum_{j=0}^{N-1}(A_{N-1}\cdots A_{j+1})q_jE_j,
\]

with the identity for an empty product. Prefix products bound every B_n.
For `bar B=N^-1 sum_{n=1}^N B_n`, the fixed head gives

\[
|\ell_k-\ell_k^*|\le
5\left[\bar B\sum_{i=0}^3|W_{i,k}|+B_N\sum_{i=4}^7|W_{i,k}|\right].
\]

If infinity-norm logit error is at most epsilon, CE error is at most 2 epsilon,
since the CE logit gradient has l1 norm at most two. A forced classification
margin above 2 epsilon also preserves that classification. Neither corollary
says an actual candidate has a small enough epsilon.

For the v2 target, combine this with Section 1. Define
`D_alpha=alpha*((1-alpha/4)*d^T A d+lambda_f*||d||^2)`. In exact arithmetic,

\[
L_{\rm free}-L_{\rm current}\le-D_\alpha+2\epsilon.
\]

Thus `2 epsilon<D_alpha` is a sufficient condition for actual CE descent.
A nonzero linear-solve residual adds `alpha e^T d` as above. This is a conditional
bound, not an assumption that the observed collocation fit is accurate enough.
Failure to prove descent with a conservative bound does not imply loss increased.

The bound can be very conservative: c_n<=30, feedback enters 80 matrix products,
and l1 is sensitive to translated reset mass. The known caps `B_n<=SPAN` and
`M_n<=2` can constrain a comparison sequence but may leave only a trivial task
bound. Aggregate MSE does not directly give pointwise E_n: for M rows the
general bound is only `max(abs(residual))<=sqrt(M*MSE)`. Gram/RHS/target-square
statistics recover the objective, not the times of largest residuals. Sharper
bounds need per-row residuals or an explicitly accounted replay. Current
acceptance therefore uses actual free rollout.

## 6. Experimental interpretation and accounting

This method uses no body JVP, VJP or BPTT. It still pays for original forwards,
retained traces, forced law transitions, phase evaluations, head solves,
constrained regressions, candidate free evaluations and final development
evaluation. Failed candidates and rejected law attempts remain in work counters
and elapsed time.

The reverse-SGD reference updates the same 32 raw coordinates for a fixed
24*32=768 training-example budget. Its complete reusable VJP computes extra
gradients for frozen parameters and inputs before selecting those coordinates;
it is not the fastest possible specialized upper-only adjoint. Inverse fitting
uses standardized effective coordinates; SGD uses raw coordinates. Their query
budgets, geometry and candidate-selection costs differ. Actual work and timing
must accompany comparisons.

The 1495 development examples were previously exposed; only the final selected
model is evaluated in this experiment. They are not an independent test. Success
would establish feasibility for this small task and checkpoint; rejection of
every candidate is also a valid outcome. Neither supports a from-scratch or
multimodal foundation-model performance claim.
