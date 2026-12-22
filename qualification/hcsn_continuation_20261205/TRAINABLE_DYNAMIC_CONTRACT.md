# Trainable HCSN dynamics: state, gradients, conditioning, and controls

This continuation audits the finite recurrence in
`qualification/hcsn_reset_identification_20261204/dynamic_flux_qualification/study.py`
at source commit `359b2a2a6b4780c0892a60f4ae981833722ba480`. It adds an
explicit recurrent Jacobian and sufficient stability bounds for training that
recurrence. It does not turn its space/time discretization into an exact
continuous diffusion. Numerical training results belong in their own result
file; none are asserted here.

## 1. Model identity

Each of N cells retains an active mass vector p in R^n and a refractory queue
q in R^L, with p,q nonnegative and sum(p)+sum(q)=1. There are n+L-1 independent
real state coordinates per cell. The three observed channels are

\[
y=Cx=(\mathbf1^Tq,\;g_A^Tp,\;g_B^Tp),\qquad x=(p,q).
\]

The published source uses fixed financial price features to define a force H,
two bounded rewards, and fixed reset probability vector kappa. Input u changes
the drift through I=I0-(D/M)u. The killed active column generator K(u) has
nonnegative off-diagonal entries and satisfies

\[
\mathbf1^TK(u)=-k(u)^T,\qquad k(u)\ge0.
\]

Fix dt>0 and h=L dt. The implemented update is

\[
R(u)=(I-dt K(u))^{-1},\quad v=R(u)p,\quad e=dt\,k(u)^Tv,
\]
\[
p^+=v+\kappa q_0,\qquad
q^+=(q_1,\ldots,q_{L-1},e).
\]

Old refractory mass releases at the end of the step. Newly released mass can
first fire in the following active step. The discrete minimum inter-event
spacing is therefore (L+1)dt, as already documented in the earlier adjoint
review. Neither resetting at the beginning of the step nor replacing the queue
with a scalar has the same transition law.

The inverse is nonnegative because I-dt K is a nonsingular M-matrix. The identity
1^T v+e=1^T p proves mass conservation. Arbitrary finite recurrent weights do
not destroy these properties when they only change admissible generator rates.
They can nevertheless cause stiff rates, saturating channels, numerical
overflow in rate evaluation, or badly conditioned training.

## 2. Exact tangent for this discrete model

For fixed geometry, reset, queue length, and dt, differentiate the solve:

\[
\delta v=R(\delta p+dt K_u v\,\delta u),
\qquad
\delta e=dt(k_u^Tv\,\delta u+k^T\delta v).
\]

The explicit k_u term is necessary. Equivalently, differentiate the conserved
mass identity to obtain delta e=1^T delta p-1^T delta v. These are two
independent algebraic checks on the implementation.

Let P_i(u_i) denote the complete stochastic transition matrix of cell i,
including the queue. Define s_i=P_i'(u_i)x_i. It is cheap to evaluate without
forming P_i or its derivative:

\[
t_i=dt R_i K_{i,u}v_i,
\qquad s_i=(t_i,0,\ldots,0,-\mathbf1^Tt_i).
\]

In particular 1^T s_i=0. For sampled feedback

\[
u_i=b_i+B_i a+\sum_jW_{ij}C_jx_j,
\]

where a is an external input and W_ij is a row of channel weights, the full
state Jacobian has blocks

\[
J_{ij}=\delta_{ij}P_i+s_iW_{ij}C_j.
\]

This is a block stochastic transition plus one feedback correction per cell.
It gives direct Jacobian-vector and transpose-Jacobian-vector products. Dropping
the second term trains a stopped-feedback surrogate, not this recurrent model.
Continuous feedback during a step is a different model; the formula above is
exact for feedback evaluated at the previous discrete state.

The existing adjoint correctly contains the transposed solve, the direct
absorption derivative, queue shift, reset pullback, recurrent C^T W^T u_bar,
and the derivative of its separately parameterized initial stationary laws.
An extension that fixes its complete initial state can omit that last term;
one that continues training the initial forcing must retain it. In the existing
endpoint convention the stationary normalization includes h+dt, not only h.

## 3. What can be proved about long-sequence stability

For a column-stochastic P define its total-variation contraction coefficient

\[
\eta(P)=\frac12\max_{j,k}\|P e_j-P e_k\|_1.
\]

It satisfies TV(Px,Py)<=eta(P) TV(x,y) for probability vectors. Define also

\[
\ell_i=\sup_{u\in U_i}\frac12\max_j\|P_i'(u)e_j\|_1,
\qquad \eta_i=\sup_{u\in U_i}\eta(P_i(u)),
\]

over an actual admissible input interval U_i. A finite sample of inputs estimates
these quantities; it does not establish their suprema. An analytic bound,
interval evaluation, or explicitly finite input set is needed for a rigorous
uniform numerical conclusion.

For channel c let o_jc=max f_jc-min f_jc be its oscillation over the complete
active/refractory state space. It is at most one for the specified rewards.
Set A_ij=sum_c |W_ijc| o_jc. Two trajectories under the same external input obey

\[
d_i^+\le\eta_i d_i+\ell_i\sum_j A_{ij}d_j,
\qquad d_i=\operatorname{TV}(x_i,\widetilde x_i).
\]

Proof: split P(u)x-P(v)y into P(u)(x-y)+(P(u)-P(v))y, apply stochastic
contraction to the first part and the mean-value derivative bound to the
second. For a bounded channel, its expectation difference is bounded by its
oscillation times TV. Substituting the feedback expression gives the result.

Thus spectral radius rho(diag(eta)+diag(ell) A)<1 is a sufficient global
incremental contraction condition in an appropriate weighted maximum norm.
The easier sufficient condition max_i[eta_i+ell_i sum_j A_ij]<1 can be checked
without an eigenvalue solve. This is a sufficient condition, not a necessary
condition for trainability or even for stable trajectories.

### Deterministic refractory delay prevents a naive one-step claim

If L>=2, two different refractory queue columns are disjoint after one update;
therefore eta(P)=1. For L=1 and a reset vector with zero entries, an active
column and the reset column also need not provide a useful strict bound.
Single-step positivity and mass conservation must not be reported as strict
mixing. A stable frozen generator spectrum alone also does not prove uniform
contraction of time-varying products.

There is an explicit block criterion. Suppose all admissible matrices for cell
i dominate a common nonnegative entrywise lower envelope E_i. Then every
m-step externally driven product dominates E_i^m. Define

\[
\beta_m=\min_i\sum_r\min_j(E_i^m)_{rj}.
\]

The contraction coefficient of every such m-step product is at most 1-beta_m.
The reset/queue graph and positive active resolvent give positive overlap for
sufficiently large m on a compact, nondegenerate input domain. The bound can
be very small; that is a conditioning finding rather than permission to replace
it by a favorable estimated spectral gap.

Let g=max_i ell_i sum_j A_ij. A conservative closed-loop block bound is

\[
\max_i d_i(t+m)\le\big[(1+g)^m-\beta_m\big]\max_i d_i(t).
\]

To prove it, propagate the initial difference by the product along one
trajectory, which contracts by at most 1-beta_m. A feedback difference
injected at step s contributes at most g d(t+s); subsequent stochastic
propagation is nonexpansive. The elementary bound d(t+s)<=(1+g)^s d(t), summed
over s=0,...,m-1, gives the displayed coefficient. Strict contraction follows
if (1+g)^m<1+beta_m. The proof remains valid with a fixed sequence of exogenous
inputs and common uniform constants.

### A direct derivative bound for the fitted-rate discretization

The source uses B(z)=z/(exp(z)-1), with -1<=B'(z)<=0. The fitted up/down input
derivatives satisfy |up_u|+|down_u|=D/(M dx) at interior nodes. Reflection
removes the upper rate and its derivative. Consequently

\[
\|K_u\|_1\le\frac{2D}{M dx},\qquad
\|R\|_1\le1,\qquad
\ell_i\le dt\|K_{i,u}\|_1\le\frac{2dt D}{M dx}.
\]

For the last bound use R'=dt R K_u R. On an active probability column the
complete derivative consists of R' p and minus its total mass in the newest
queue slot, whose combined TV is no larger than ||R'p||_1. Refractory columns
have zero input derivative. This bound concerns the finite generator and does
not use a continuous-diffusion sensitivity bound for a different process.

## 4. Stability and useful memory are separate requirements

A strict contraction factor c<1 bounds the propagation of state perturbations
and, with bounded parameter forcing, yields a geometric sensitivity sum. The
same factor also erases information about early input exponentially. A task
requiring a delay of T steps can fail when c^T is too small even though every
invariant and gradient test passes. Increasing recurrent gains to recover
memory can raise both conditioning and saturation problems.

The meaningful numerical diagnostics are therefore task-horizon restricted:

- Full adjoint versus centered directional finite differences, including a
  direction through the recurrent weights and any trained initialization.
- Per-cell mass error, minimum mass, finite rates, and finite gradients over
  every accepted training update.
- The response to early and late content under the same query. Report their
  sensitivity versus the required delay, rather than only final loss.
- Output covariance or Jacobian singular values that expose nearly identical
  A/B channels. Three outputs of a single scalar stationary input do not by
  themselves create three independent controllable directions.
- Validation and held-out performance, wall time, and actual training steps.

For sensitivity norms restrict perturbations to the zero-mass tangent space of
each cell. A full-state Markov matrix necessarily contains a mass eigenmode at
one; including that unphysical perturbation can obscure the memory modes that
matter. A cotangent may be centered by a per-cell constant without changing
pairings with legitimate zero-mass parameter/state variations. Such centering
is a numerical representation choice, not a replacement for the full adjoint.

## 5. Fair controls for the proposed eight-cell experiment

The existing n=104,L=5 discretization has 108 independent state coordinates per
cell, or 864 for eight cells. A cell-count-matched eight-state tanh recurrence
is therefore not state matched. Reducing to n=26 preserves the three reset
locations on dx=0.05 but changes spatial accuracy; its discrete model and
reported state budget must be identified explicitly.

Use separate comparisons with stated questions:

1. **Identical dynamic state and trainable parameter budget:** retain the same
   active grid, queue, reset, input map, and learned inter-cell connections.
   Compare financial H and rewards with ordinary drift H(x)=x and fixed bounded
   generic rewards. A two-by-two comparison of financial/generic force and
   financial/generic readout separates their effects. It directly tests whether
   the He–Xiong structure helps beyond an equally large probability memory.
2. **Parameter/cell control:** use the proposed small tanh recurrent baseline
   with its exact parameter and state counts. It answers a practical compact
   baseline question; report the state mismatch in the result table.
3. **State-matched structured control:** give a stable ordinary recurrence the
   same independent hidden-state budget, with fixed local mixing and only the
   same learned input/inter-cell/readout interfaces. Use multiple frozen local
   mixing seeds. Matching dense trainable matrices instead would substantially
   change the parameter budget.

A channel-readout ablation does not remove a channel from the neuron if its
price still contributes to the force H. State explicitly whether the ablation
changes only transmitted output, only internal force, or both. A model may
otherwise retain the mechanism supposedly removed.

The delayed-new-information labels must be determined independently of the
HCSN implementation and its pricing functions. Split independent sequences
before tuning; preserve the final held-out set. Include variable delay,
distractors, a wait followed by genuinely new content, and queries where the
correct answer changes when that new content changes. A task solved from the
query alone is not evidence of learned temporal memory. If labels can be
recovered from elapsed time or a shared random seed, correct the task and retain
the invalid result as an audit finding.

Compare actual end-to-end training time at comparable held-out quality. Forward
operator speed, direct local edits, and whole-network learning are distinct
measurements. A single small task can establish an operational trainable
prototype; it cannot establish a multimodal scaling advantage over Transformers.

## Sources and relationship to prior work

The original pricing model is He and Xiong, *Rollover Risk and Credit Risk*,
*Journal of Finance* 67(2), 391–430 (2012), DOI
<https://doi.org/10.1111/j.1540-6261.2012.01721.x>; author version:
<https://www.princeton.edu/~wxiong/papers/rollover.pdf>. Its equity matching and
smooth-pasting conditions do not impose a zero derivative on the first-hit
probability. Equity/default prices are not themselves forces without an added
feedback equation.

Probability flux with absorbing thresholds, resets, and population densities
is established integrate-and-fire machinery; see the authors' online
*Neuronal Dynamics*, Section 13.3:
<https://neuronaldynamics.epfl.ch/online/Ch13.S3.html>. The present contribution
is the explicit training and comparison contract for this repository's
price-derived drift and bounded outputs. Its originality and task utility
require separate evidence.
