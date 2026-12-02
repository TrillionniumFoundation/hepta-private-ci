# A constructive learner without backpropagation, with exact limits

This is an independent mathematical construction and a finite rational control,
not a new production training profile or a native Hepta qualification. The proof
below supplies a positive learning result under stated sampling assumptions. It
does not infer those assumptions from a certificate, content hash, event ID,
permission grant, or number of users.

## 1. Setup and precisely defined objective

Fix finite integers d >= 1 and k >= 1. Let (X_i,Y_i), i=1,...,n, and a fresh
(X,Y) be independent with a common, stationary distribution, X in [0,1]^d,
and Y in {e_1,...,e_k}. Let mu(x)=E[Y|X=x]. The representation producing X
is fixed and measurable. A separate admission process must establish legitimate
use of each distinct event. Distinct means distinct events, not distinct values
of X or Y; genuine repeated values are allowed. Authorization and unique IDs
neither establish independence nor make a selected/adaptive stream stationary.

Consistency is relative to this X: if the representation merges raw contexts
that require different actions, the learner can only learn their conditional
average. A stationary mixture of teachers defines a mixture target; it does not
automatically select the most useful teacher or combine their best behaviors.

At deterministic level ell >= 0, split each axis into 2^ell dyadic intervals.
Use half-open intervals and include endpoint 1 in the final interval. Their
products form m=2^(d ell) disjoint cells B_j, of diameter at most
sqrt(d) 2^(-ell). The ordered label interpretation and partition are fixed.

Define N_j=sum_i 1{X_i in B_j}, S_j=sum_i Y_i 1{X_i in B_j}. Fit only one
coefficient vector w_j per bin, with **no additional trainable global bias**:

$$
J_n(w)=\sum_{i=1}^n\|w_{b(X_i)}-Y_i\|_2^2+\sum_{j=1}^m\|w_j\|_2^2.
$$

This is a SUM loss with a zero-centered ridge of lambda=1 once. If a MEAN loss
is used, its matching penalty is 1/n for n>0, not a fixed mean-loss penalty 1.
Completing squares independently in each bin gives

$$
\hat w_j=\frac{S_j}{N_j+1},\qquad
J_n(w)-J_n(\hat w)=\sum_j(N_j+1)\|w_j-\hat w_j\|_2^2.
$$

The unique minimizer therefore needs counts, sums, and division, with no
backpropagation, gradient iteration, or learned encoder. Empty bins return zero.
The coefficient sums are N_j/(N_j+1), so scores need not sum to one; the
classification proof below does not assume that estimated scores are probabilities.

## 2. Finite-sample conditional risk

Let p_j=P(X in B_j)>0, mu_j=E[Y|X in B_j], and
v_j=E[||Y-mu_j||_2^2 | X in B_j]=tr Cov(Y|B_j)=1-||mu_j||_2^2.
Here variance means the trace of the vector covariance, not a matrix norm.
Conditional on N_j=r, the r labels inside the bin have their conditional iid
law. Thus E[S_j|r]=r mu_j and E[||S_j-r mu_j||^2|r]=r v_j. The cross term
vanishes, giving the exact identity

$$
\mathbb E[\|\hat w_j-\mu_j\|_2^2\mid N_j=r]
=\frac{r v_j+\|\mu_j\|_2^2}{(r+1)^2}
\leq\frac1{r+1}.
$$

This includes r=0. The inequality uses v_j>=0, ||mu_j||^2<=1 and
v_j+||mu_j||^2=1. It does not require p_j to be bounded away from zero.

For N~Binomial(n,p), combinatorial cancellation gives, for p>0,

$$
\mathbb E\frac1{N+1}
=\frac{1-(1-p)^{n+1}}{(n+1)p}.
$$

The division-free form holds for every p in [0,1], including p=0:

$$
p\,\mathbb E\frac1{N+1}
=\frac{1-(1-p)^{n+1}}{n+1}\leq\frac1{n+1}.
$$

At p=0, N=0 and E[1/(N+1)]=1; only the *weighted* contribution is zero.
At n=0 the identity becomes p=p. There is no undefined 0/0 convention.

## 3. Population risk and consistency

Let mu_ell(x)=mu_j on B_j (choose zero on zero-mass bins), and define the
approximation error A_ell=E||mu_ell(X)-mu(X)||_2^2. For every fixed training
sample, orthogonality to bin-constant functions yields

$$
\mathbb E_X\|\hat w_{b(X)}-\mu(X)\|_2^2
=A_\ell+\sum_jp_j\|\hat w_j-\mu_j\|_2^2.
$$

Taking training expectation and using the identities above proves

$$
\mathbb E_{D_n,X}\|\hat f_{n,\ell}(X)-\mu(X)\|_2^2
\leq A_\ell+
\frac{\sum_j[1-(1-p_j)^{n+1}]}{n+1}
\leq A_\ell+\frac{m}{n+1}.
$$

For an independent test label, this is also expected *excess squared prediction
risk*: R(f)-R(mu)=E||f(X)-mu(X)||^2. Irreducible label noise is not claimed to
vanish. The outer expectation includes the random training set.

The dyadic sigma-fields are nested and generate the Borel sigma-field of the
cube. Their step-function subspaces have dense union in L2(P_X): indicators of
the generating dyadic algebra approximate indicators of Borel sets in finite
measure, and simple functions approximate L2 functions. Conditional expectation
onto each subspace is its orthogonal projection. For any epsilon>0, approximate
mu by a step function at some finite level L with L2 distance <epsilon. Every
level ell>=L contains that function, so projection error is at most epsilon.
Consequently A_ell -> 0. No density, smoothness, or uniform-mass condition was
used.

For n>=1 choose

$$
\ell(n)=\left\lfloor\frac{\log_2 n}{2d}\right\rfloor,
\qquad m(n)=2^{d\ell(n)}\leq\sqrt n.
$$

For n=0 set ell(0)=0, m(0)=1; the bound m<=sqrt(n) is **not** asserted at zero.
For fixed finite d, ell(n)->infinity and m(n)/(n+1)->0, hence expected excess
squared risk tends to zero for every distribution in the stated class. Markov's
inequality also gives convergence in probability of the integrated error. This
argument does not claim almost-sure convergence or a distribution-free rate for
A_ell. The estimation term alone is O(n^(-1/2)); A_ell may converge arbitrarily
slowly. The first increase of level requires n>=2^(2d), exposing exponential
dimension dependence even before discussing implementation cost.

## 4. Classification and fixed-point precision

Choose a deterministic tie rule, g(x)=argmax_a f_a(x), and
g*(x)=argmax_a mu_a(x). Pointwise,

$$
\mu_{g^*}-\mu_g
\leq (\mu_{g^*}-f_{g^*})+(f_g-\mu_g)
\leq\sqrt2\|f-\mu\|_2.
$$

The case g=g* is zero. Taking expectations and Cauchy-Schwarz proves expected
classification excess risk <=sqrt(2 E||f-mu||^2). This is teacher-label
classification risk on this stationary feature distribution, not environmental
utility, safe tool execution, or performance on states reached by another policy.

Let Q=2^24. **Round to nearest** each final bin score to an integer multiple of
1/Q, with any fixed tie rule. Each component error is at most 1/(2Q), giving
eta=sqrt(k)/(2Q). Minkowski in the joint (D_n,X) L2 space gives

$$
\mathbb E\|\hat f_Q-\mu\|_2^2
\leq\left(\sqrt{A_\ell+m/(n+1)}+\eta\right)^2.
$$

Floor or toward-zero truncation is a different quantizer: on these nonnegative
scores its error is <1/Q per component, so the safe analogous eta is sqrt(k)/Q.
There is no silent half-grid guarantee for truncation. For a hypothetical exact
one-hot bin activation Q and zero fixed bias, an integer affine readout returns
the selected coefficient exactly; this does not assert that a real encoder can
produce that activation or mint a SharedFeatureBatch.

With fixed Q, the bound supplies a nonzero precision allowance, not exact
universal regression consistency. For constant mu=(1/3,2/3), nearest Q24
rounding leaves squared error exactly 2/(9Q^2), since Q mod 3=1. This is an
explicit positive limit for this distribution, not a lower bound for every
distribution. Even universal classification consistency can fail at fixed Q:
mu=(1/2-delta,1/2+delta), delta=1/(4Q), rounds to (1/2,1/2). A first-class tie
rule incurs class excess 2delta=1/(2Q). Growing Q_n->infinity restores the
vanishing precision term under the same other assumptions; no such precision
revision protocol is implemented here.

## 5. Distributed merge and why splitting needs information

For disjoint admitted events interpreted under the same partition, fixed
representation, ordered labels and objective, merge only the sufficient data
N_j=sum_s N_js and S_j=sum_s S_js, then apply the one global +1 prior. These
integer sums are associative and commutative, and reproduce the centralized
optimizer exactly in rational arithmetic. They do not authenticate the events.
Non-iid shards still obey this algebra; the population theorem needs the pooled
sampling assumptions in Section 1, which algebra cannot supply.

With two genuine one-row shards in one bin, labels e_1 and e_2, the correct
combined prediction is (1/3,1/3). Averaging the shard fits gives (1/4,1/4).
Adding each shard's +1 to the merged precision also gives (1/4,1/4), the solution
to a different two-prior objective. Unique event IDs prevent a particular local
duplicate only when the issuer actually binds those IDs to events; renaming an
event is not evidence of a second independent observation.

Coarse moments cannot determine child moments. Two worlds with X values 1/4
and 3/4 and labels (e_1,e_2), respectively (e_2,e_1), both give parent
(N,S)=(2,(1,1)); their left/right children differ. A level increase must replay
the original authorized records, or read already maintained sufficient fine
statistics. No function of parent N,S can reconstruct both worlds correctly.
Exact indefinite refinement therefore needs retained information beyond the
current coarse moments. Re-encoding or replay costs, authorized retention,
revocation, and time/memory bounds are separate engineering obligations.

This construction uses a deterministic partition hierarchy. It establishes no
spontaneous neural topology, feature discovery, or general foundation-model
training. For fixed m, lookup/update touches one bin, but counts need O(log n)
bits and materializing all score rows costs O(mk); refinement can require replay.
Absence of BP does not by itself prove a wall-time advantage over another learner.

## 6. Off-policy utility is unidentifiable from these logs

Take a constant context and two actions a0,a1. The logging policy always chooses
a0 and observes deterministic reward 1/2. World L has rewards (1/2,0), and
world H has rewards (1/2,1). Every finite or infinite logging trace is identical
in both worlds, including genuine distinct event identities and one-hot a0
labels. A target policy that always chooses a1 has improvement -1/2 in L and
+1/2 in H. Any function of only those logs has the same output law in both
worlds and cannot correctly certify the sign in both. Even randomized inference
cannot identify a fact absent from the observed distribution.

More identical-policy users cannot fix this lack of support. Exploration with
known coverage, a justified structural model, or independent intervention data
would be additional assumptions/evidence. Perfect teacher imitation alone does
not resolve the two worlds or issue a useful-work reward certificate.

## 7. Actual Hepta boundary and literature context

At the requested audit base `544b4cee4a0535888ec81c994dcf8dbb4d79d29e`,
`cell_head_ridge.rs::validate_plan/validate_samples` bounds non-bias width to 64
and nonempty samples to 256; `fit_with_objective` appends 1.0 and trains bias as
well as weights around an actual parent. The later published ActionOnly
statistics at `64b790b87e799adfa184652a9a32020ff10b4a1d` preserve these bounds,
fixed-parent and declared context equality, genuine batch ownership, feature
generation, and DENY_ALL. They do not implement this growing-bin learner.

A one-observation indicator example makes the bias distinction concrete. With
target 1 and lambda=1, bin-only fitting gives w=1/2. With a trainable additional
bias, minimizing (w+b-1)^2+w^2+b^2 gives w=b=1/3 and prediction 2/3. Thus the
closed-form theorem is not obtained merely by passing indicator features to the
existing fitter; it needs a separate, explicitly specified objective/profile.

Andrew Nobel, *Histogram Regression Estimation Using Data-dependent Partitions*,
Annals of Statistics 24(3), 1084-1105 (1996), provides broader consistency
context for histogram estimators. Its author's PDF is dated September 1995.
The present zero-prior finite-sample derivation and rational controls are written
out above and are not attributed to Nobel's paper or claimed as a new research
discovery. We do not import the paper's stronger almost-sure/data-dependent
partition conclusions into this narrower argument.

- [Author PDF](https://nobel.web.unc.edu/wp-content/uploads/sites/13591/2017/01/histreg.pdf)
- [Publisher article, DOI 10.1214/aos/1032526958](https://projecteuclid.org/journals/annals-of-statistics/volume-24/issue-3/Histogram-regression-estimation-using-data-dependent-partitions/10.1214/aos/1032526958.full)
- [Pinned audit-base fitter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/544b4cee4a0535888ec81c994dcf8dbb4d79d29e/codex-rs/hepta-neuron/src/cell_head_ridge.rs)
- [Pinned ActionOnly statistics](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/64b790b87e799adfa184652a9a32020ff10b4a1d/codex-rs/hepta-neuron/src/cell_head_action_only_statistics.rs)
