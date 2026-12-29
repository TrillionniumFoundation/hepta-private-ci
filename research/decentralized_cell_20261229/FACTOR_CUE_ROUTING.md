# Factor-cue routing: exact identification and bounded-error transfer

Date: 2026-12-29, America/New_York.

This supplement concerns the supplied two-stage factor-cue family in
COMPOSITION_THEORY.md. It does not change the frozen cloud experiment.
An exact rational checker is provided in factor_cue_exact_check.py.

## 1. Objects and assumptions

Let there be m >= 1 first-stage and n >= 1 second-stage identities, with
N = m+n. Mathematical indices start at 1. For pair (i,j), define its target

\[
b_{ij}=e_i+e_{m+j}\in\mathbb R^N.
\]

The target is the concatenation of two one-hot vectors. Let G be the observed
bipartite graph on all N named vertices, and let B have the observed b vectors
as columns. Clean cues obey one common unknown transformation

\[
c_{ij}=U b_{ij},
\]

where U is fixed and invertible. Orthogonal U is a special case. The learner
receives observed cues and their component labels; the learner does not need
U itself. Identities and the transformation must remain consistent across
observed and unobserved pairs.

A linear router R outputs N scores. Exact interpolation means R c_e = b_e
for every observed edge e. This is a condition on the fitted router, not a
property automatically supplied by ridge regression, correct training argmax,
or merely seeing each component.

The full Cartesian product is the algebraic family considered here. Execution
still requires actual compatible port semantics and source/runtime permission.
An algebraically identifiable pair is not an authorization to execute it.

## 2. The observed span for a connected bipartite graph

Define

\[
q=(1_m,-1_n).
\]

Every observed column is orthogonal to q, so span(B) is contained in q-perp.
Conversely, a vector h in the nullspace of B-transpose satisfies

\[
h_i+h_{m+j}=0
\]

on every observed edge. Connectivity propagates these equalities: all left
entries equal one scalar a and all right entries equal -a. Thus the nullspace
is exactly span(q). By rank-nullity,

\[
\operatorname{span}(B)=q^\perp,\qquad
\operatorname{rank}(B)=m+n-1.
\]

This is the unsigned incidence matrix of a bipartite graph. The bipartite
assumption is essential to this particular nullspace formula.

Every pair b_ij in the full Cartesian product belongs to q-perp. Therefore,
for any linear R that exactly interpolates all observed edges,

\[
(RU-I)B=0
\quad\Longrightarrow\quad
R U b_{ij}=b_{ij}
\]

for every pair, including compatible pairs never observed during fitting.

The router is identified on the cue subspace U(q-perp), not on all of R^N.
For example, all matrices

\[
R=(I+v q^\top)U^{-1},\qquad v\in\mathbb R^N,
\]

agree on every pair cue. Distinct matrices can therefore induce exactly the
same routing behavior on this family. The theorem is about on-family values,
not unique recovery of U or the entire router matrix.

## 3. Constructive transfer along an observed path

Connectivity gives an explicit representation. A path from left i to right j
has odd length ell. If its consecutive observed edges are e_1,...,e_ell, then

\[
b_{ij}=\sum_{r=1}^{\ell}(-1)^{r+1}b_{e_r}.
\]

Interior vertex contributions cancel. Both endpoint coefficients are +1.
The coefficients alpha have sum 1 and l1 norm ell.

For the m=n=4 observed cycle used by the experiment,

\[
E=\{(i,i),(i,(i+1)\bmod 4): i=0,1,2,3\},
\]

using zero-based indices in this display, every unseen pair has an observed
path of length three. Thus no unseen pair needs more than three signed
observed columns for this construction.

This also explains the intercept case used by the experiment. If
F(c)=Rc+a is affine and exactly interpolates the observed targets, then

\[
F\!\left(\sum_e\alpha_e c_e\right)
=\sum_e\alpha_e F(c_e)
\]

because sum(alpha)=1. Exact interpolation therefore extends to all pair cues
for affine routers as well. More generally, any representation of a pair by
observed b columns has coefficient sum 1, since every column and every target
has coordinate sum two.

## 4. Disconnected graphs: values need not be unique across components

Suppose G has k connected components, counting isolated vertices. For each
component C define q_C as +1 on its left vertices, -1 on its right vertices,
and zero elsewhere. The vectors q_C have disjoint support. The same edge
equations give

\[
\operatorname{span}(B)
=
\{x:q_C^\top x=0\text{ for every }C\},
\qquad
\operatorname{rank}(B)=N-k.
\]

An unobserved pair whose endpoints are in the same component is still in this
span. A pair whose endpoints are in different components is not.

Here are two actual linear extensions. Choose a component C and a vector v.
The matrices

\[
R_0=U^{-1},\qquad
R_1=(I+v q_C^\top)U^{-1}
\]

agree with every observed target. For a cross-component pair with its left
endpoint in C and its right endpoint outside C, their outputs differ by v.
This proves nonuniqueness of the cross-component linear value. It does not
prove that every interpolating router, or the minimum-norm router, has an
incorrect argmax.

For a concrete rational example take U=I and m=n=4. Observe the two complete
K2,2 groups L={0,1}, R={0,1} and L={2,3}, R={2,3}. Let

\[
q_C=(1,1,0,0,-1,-1,0,0),\qquad v=2e_1,
\]

where vector indices in this example are zero-based. On the unseen pair
(0,2), R_0 returns b_02, while R_1 returns b_02+2e_1. Both fit all eight
observed edges exactly, but the second extension selects left identity 1.

There is also a useful counterexample to an excessive conclusion. Let S be
the observed span and

\[
P_S=I-\sum_C\frac{q_Cq_C^\top}{\|q_C\|_2^2}.
\]

For U=I, P_S is the unique minimum-Frobenius-norm exact linear interpolator.
Indeed any interpolator has R P_S=P_S, so R=P_S+R(I-P_S), with orthogonal
Frobenius summands. The minimum sets the second summand to zero.

In the two K2,2 groups above, P_S does not reproduce the exact concat vector
on cross-component pairs, but its separate left and right argmax are correct
on all sixteen pairs. On (0,2), its output is

\[
(3/4,-1/4,1/4,1/4,\;1/4,1/4,3/4,-1/4).
\]

Thus disconnectedness establishes a missing uniqueness guarantee. It does
not by itself establish failure of this particular minimum-norm argmax rule.

## 5. Approximate interpolation and noise propagation

This section uses the infinity norm for score vectors and its induced matrix
norm, max_row_sum(abs(R)). These are explicit score/margin bounds, separate
from the Euclidean output bounds in COMPOSITION_THEORY.md.

First assume clean cues. For any representation b_* = sum(alpha_e b_e), let
r_e=F(c_e)-b_e, where F is linear or affine and sum(alpha)=1 in the affine case.
Then

\[
F(c_*)-b_*=\sum_e\alpha_e r_e,
\]

and therefore

\[
\|F(c_*)-b_*\|_\infty
\le\sum_e|\alpha_e|\|r_e\|_\infty
\le\|\alpha\|_1\epsilon_{\mathrm{obs}}
\]

when every observed residual is at most epsilon_obs. Choosing a shortest
observed path gives amplification at most its length. In the connected
eight-cycle, the sufficient uniform unseen-score bound is 3 epsilon_obs.
It is a worst-case bound, not an assertion that all unseen errors equal it.

Now let the observed and test cues contain additive noise:

\[
\widetilde c_e=U b_e+\xi_e,\qquad
\widetilde c_*=U b_*+\xi_*.
\]

For the actual fitted F(c)=Rc+a, define observed residuals
rtilde_e=F(ctilde_e)-b_e. The exact identity is

\[
F(\widetilde c_*)-b_*
=
\sum_e\alpha_e\widetilde r_e
+
R\left(\xi_*-\sum_e\alpha_e\xi_e\right).
\]

Thus, with beta=norm_1(alpha),

\[
\|F(\widetilde c_*)-b_*\|_\infty
\le
\beta\epsilon_{\mathrm{obs}}
+
\|R\|_{\infty\to\infty}
(\sigma_*+\beta\sigma_{\mathrm{obs}}).
\]

The bounds on residuals and cue noise must actually hold. No independence
between the trained router, its residuals and its training noise is needed
for this deterministic inequality. Label noise would require its own
additional term; the formula assumes the component-label targets are correct.

## 6. Margins and what the theorem does not supply

For either factor group, let the desired ideal score exceed every competing
score by gamma>0. If every score coordinate is perturbed by at most epsilon,
then each desired-versus-competitor gap is at least gamma-2 epsilon.
Consequently gamma>2 epsilon is sufficient for a unique correct argmax.

The one-hot concat target has gamma=1 in both groups. An infinity-norm error
strictly below 1/2 therefore gives correct routing for both stages.
Combining this with the clean eight-cycle bound gives the sufficient condition

\[
\epsilon_{\mathrm{obs}}<1/6.
\]

At equality a tie can occur. Neither equality nor an arbitrary tie-breaking
rule gives the same uniform guarantee.

The exact checker includes a sharp eight-cycle example. With zero-based
indices, let

\[
h=\epsilon(1,-1,-1,1,-1,0,2,0),\qquad
R=I+(e_1-e_0)h^\top.
\]

The maximum observed infinity-norm residual is epsilon. On unseen pair (0,2),
the residual is 3 epsilon (e_1-e_0). At epsilon=1/6 the two leading left
scores tie; at epsilon=1/5 the unseen left argmax is wrong even though every
observed-edge argmax remains correct. At epsilon=1/10 the stated sufficient
margin bound holds for all sixteen pairs.

The frozen experiment uses nonzero ridge regularization and Gaussian cue
noise. Ridge does not automatically interpolate exactly. Gaussian noise has
unbounded support, so a deterministic finite sigma cannot be assumed for
every possible run. A probabilistic application needs a separately justified
noise event and its risk budget, plus measured or proved residual and router
norm bounds. This supplement does not certify that the frozen numerical
experiment meets those conditions.

## 7. Exact checker and scope

Run:

    python3 factor_cue_exact_check.py --output factor_cue_exact_check.json

The checker uses fractions.Fraction and exact Gaussian elimination, not
floating-point rank tolerances. It checks two invertible transformations,
including a nontrivial rational orthogonal transformation. Routers in the
connected case are solved from the observed cue/target matrices without
being given U. It checks every one of the sixteen pairs, path identities,
the two disconnected extensions, the minimum-norm projection example,
the sharp approximate-interpolation construction, and the noisy residual
identity and margin sufficient condition.

These finite checks validate the stated examples and implementation of the
algebra; the general proof is the argument above. They are not a benchmark
of real users, a general nonlinear router theorem, permission evidence,
or a replacement for the frozen experiment's statistical qualification.
