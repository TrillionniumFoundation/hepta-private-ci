# Observable composition, local fitting and conditional admission

Date: 2026-12-29, America/New_York.

## 1. The learned object and its supplied structure

A trajectory exposes local inputs, outputs, tool identities and declared
input/output profiles. In this experiment a node is a bounded affine map. The
learner fits the observed nodes, extracts observed edges and forms their typed
compatibility closure. Two layers of m and n nodes admit at most mn paths.
The observed edge set can be a strict subset of that closure.

This is structural extension inside a specified family: new combinations can
be proposed without fitting each full-path model. Port profiles, two-stage
depth and the affine family are supplied. Equal dimensions do not establish
compatibility. Product integration must bind encoder, normalization, units,
state generation, permissions and numerical semantics. The synthetic type
names describe one closed environment, not an authorization mechanism.

## 2. Local identification from observed calls

Write an affine tool in augmented coordinates as y = W z + e. For n records
and anchor W0, let G = sum(z z^T)/n and E = sum(e z^T)/n. The mean-loss ridge
solution satisfies

\[
\widehat W(G+\lambda I)=WG+E+\lambda W_0.
\]

Subtract W(G+lambda I). If the smallest eigenvalue of G is at least mu >= 0
and lambda > 0, then

\[
\|\widehat W-W\|_F
\le \frac{\|E+\lambda(W_0-W)\|_F}{\mu+\lambda}.
\]

Indeed, multiply the residual identity on the right by (G+lambda I)^(-1);
its spectral norm is at most 1/(mu+lambda). This finite-data identity needs no
IID assumption. Statistical bounds for E and persistent excitation require
additional sampling assumptions. Repeated observations on the same small
subspace need not improve mu.

This identity uses an exact normal-equation solution. For actual returned
parameters Wtilde, define T = sum(y z^T)/n and the residual
R = Wtilde(G+lambda I) - (T+lambda W0). Then

\[
\|\widetilde W-W\|_F
\le \frac{\|E+\lambda(W_0-W)\|_F+\|R\|_F}{\mu+\lambda}.
\]

Thus a floating-point solve or Q24 rounding needs its actual residual term.
A rigorous numeric bound additionally needs controlled error in computing R,
norms and the eigenvalue lower bound. A point estimate alone does not establish
these numerical premises.

Workers must merge unnormalized moments and counts, divide by total n, then
add one global prior. An unweighted average of worker means changes this
objective when sample counts differ. This experiment uses mean-loss ridge;
the earlier Rust extension uses unnormalized sum loss. Their regularization
constants coincide only after matching the scaling and the pinned contract:
lambda_sum = n * lambda_mean for the same n records and the same prior.

## 3. An unseen pair can consist of identified operators

Let A_i and B_j be affine tools. A pair (i,j) may be absent from every observed
trace even when each operator has been observed on a design sufficient to
identify its global affine profile.

All vector errors in this section and Section 4 use the Euclidean 2-norm;
operator norms are the induced 2-norm. Let D_x be the input domain and D_Bj a
domain containing A_i(D_x). Require the second fitted tool to be defined on
both A_i(D_x) and Ahat_i(D_x), with its runtime input constraints satisfied.
Suppose the first bound holds for every x in D_x and the second for every u
in D_Bj:

\[
\|\widehat A_i(x)-A_i(x)\|\le\epsilon_A,\qquad
\|\widehat B_j(u)-B_j(u)\|\le\epsilon_B.
\]

Then

\[
\|\widehat B_j(\widehat A_i(x))-B_j(A_i(x))\|
\le \|\widehat B_{j,\mathrm{linear}}\|_{\mathrm{op}}\epsilon_A+\epsilon_B.
\]

Insert and subtract Bhat_j(A_i(x)); the first difference is the linear part
of Bhat_j applied to the first-stage error. No paired training record for
(i,j) is needed for this bound. Coordinate clipping to [-1,1] cannot increase
distance to a true target in that box.

The profile assumption matters. An unrestricted nonlinear B_j can agree at
every observed intermediate state yet differ elsewhere. Its behavior on a
new A_i's range is then not identified. Typed compatibility alone does not
establish generalization to states reached through a new edge.

## 4. Observable routing is a separate requirement

Let the router choose the correct pair with failure probability at most eta.
If the correct-path vector error is bounded by delta for p output coordinates,
and both prediction and target are in [-1,1]^p, then

\[
\mathbb E[\mathrm{MSE}]\le \delta^2/p+4\eta.
\]

Use the operator bound on correct routing and the maximum squared coordinate
error on incorrect routing. No independence between routing and operator
error is required. For the experiment's normalized loss L = MSE/4,
E[L] <= delta^2/(4p) + eta. Separate factor routers give
eta <= eta_A + eta_B by a union bound. This is conditional on the stated
routing error bound; it does not itself prove that fitting a router learns
that bound from a given number of records.

The factor-cue condition supplies transferable observable information. The
opaque-pair condition removes that particular information. For a general
counterexample, swap the required factor pairs of two unobserved contexts in
two worlds that agree on all training and selection observations. A learner
receives identical information in those worlds; when target outputs differ,
one prediction rule cannot be correct in both. Typed closure cannot guarantee
unseen-context competence without additional identifiability assumptions.

Factorized routing scores O(m+n) nodes but assumes a factorized routing
problem. A joint scorer has O(mn) scores. Executing two cells does not remove
quadratic candidate enumeration, discovery or storage. The experiment reports
two-call inference and finite compatibility closure separately.

## 5. Conditional inference usefulness against complete predictors

Freeze one candidate C and K complete controls before fresh qualification.
Let loss be in [0,1], and a declared inference cost c lie in [0,cmax]. Define

\[
Y_{j,t}=
\frac{L_{j,t}-L_{C,t}+c_j-c_C}{1+c_{\max}}\in[-1,1].
\]

For any fixed stake 0 <= lambda < 1, let

\[
E_{j,t}^{(\lambda)}=\prod_{s=1}^t(1+\lambda Y_{j,s}).
\]

Under the fixed comparator's conditional null
E[Y_j,t | F_(t-1)] <= 0, each factor is nonnegative and

\[
\mathbb E[E_{j,t}^{(\lambda)}\mid\mathcal F_{t-1}]
\le E_{j,t-1}^{(\lambda)}.
\]

Thus E is a nonnegative supermartingale starting at one. A fixed convex
mixture over the three predeclared stakes remains a supermartingale.
Ville's inequality gives P(sup_t E_j,t >= 1/alpha) <= alpha.

Qualification requires all K processes to cross 1/alpha at the same prefix.
If one fixed comparator j0 satisfies its conditional null throughout the
sequence, all-controls crossing is contained in j0's crossing event.
Consequently its probability is at most alpha. The minimum of the K processes
need not itself be a supermartingale; the argument never requires that claim.

This does not cover a null whose only valid comparator changes identity
arbitrarily over time. A negative unconditional average also does not imply
the conditional null under arbitrary dependent data. The experiment draws
qualification cases IID from its fixed equal seen/unseen mixture after model
selection; it does not shuffle a sample with fixed per-stratum counts.

For predeclared candidates q with nonnegative alpha_q summing to alpha_total,
a union bound controls any false qualification by alpha_total. A candidate
with alpha_q = 0 is never accepted (its threshold is infinite). Independence
between candidates is unnecessary. The two contexts share 24 paired worlds;
they are 48 declared candidate evaluations, not 48 independent worlds.
An adaptive service needs allocation before exposure and durable ownership
of risk and exposed cluster identities. Exact duplicate identifiers are not
proof that differently named data are independent.

These statements concern exact mathematical processes. The code uses
double-precision log products without interval rounding bounds. Numeric
crossing in generated data does not establish authenticated tasks, calibrated
physical costs, consent, actual rewards or production adoption.

## 6. Inference gain is not lifecycle profit

The experiment's cost is a predeclared operation-count model. It excludes
Python lookup/allocation, teacher collection, training amortization,
independent evaluation, network and energy. It therefore cannot establish
whole-lifecycle PoUW profit.

For a separate stationary horizon calculation, let g > 0 be net expected
inference gain per subsequent use, after counted per-use costs. Let C_fixed
be the additional collection, learning, evaluation, synchronization and
publication cost in the same utility units. Over a fixed horizon H,

\[
\mathbb E[\Delta U_H]=H g-C_{\mathrm{fixed}}.
\]

Positive expected lifecycle gain requires H > C_fixed/g. If a valid lower
bound g_L > 0 is available, H g_L > C_fixed is a sufficient conservative
condition. Changing task distributions, correlated usage and utility costs
require their own assumptions; a single favorable per-use result does not
justify an arbitrary amortization horizon. The sign-testing e-process above
does not by itself supply a numerical lower confidence bound g_L; such a bound
needs a separately stated construction and coverage risk.

## 7. Interpretation

A positive result would show that locally fitted affine operators, observable
factor information and typed compatibility closure support some unseen
compositions in the sampled environment. The uniform claims in Sections 2-4
remain conditional on their identification, residual, domain and routing
premises. Seeing every component and edge does not verify those premises. It would not establish unrestricted graph birth/pruning,
learned ports, independent-user growth, open language competence or whole-model
BP replacement. The pooled control receives final-output supervision, whereas
composed/dense controls additionally use intermediate calls and component IDs.
Parameter counts and this information difference are explicit.

The sparse candidate and the dense complete control share fitted cells and
factor routers. Their comparison isolates a useful inference tradeoff more
closely than a claim that every difference from the pooled head is caused by
the solver. Every control and both context conditions are retained.
