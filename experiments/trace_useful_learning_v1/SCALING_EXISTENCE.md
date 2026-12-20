# A constructive growing-Cell consistency result without backpropagation

This is standard histogram regression mathematics, stated here as a concrete
existence construction. A deterministic grid router and constant-output Cells
can consistently learn a fixed conditional mean from increasing independent
data using only counts, sums, and closed-form updates. No gradient or BP is
needed. The construction does not establish learned organization, real-agent
integration, useful-work credit, or completion of a foundation model. It is
separate from the finite native implementations and recorded experiments.

## 1. Assumptions, estimator, and risk

Let (X_i,Y_i), i=1,...,n, be independent, identically distributed user-level
pairs, with n>=1, X uniform on [0,1]^d, and d>=1. A fresh test input X is
independent of training. Assume

\[
f(x)=\mathbb E[Y\mid X=x],\qquad |f(x)|\le B,\qquad
|f(x)-f(x')|\le L\|x-x'\|_2,\qquad
\operatorname{Var}(Y\mid X=x)\le\sigma^2.
\]

The bounds hold almost everywhere, using a Lipschitz version of f. Noise may
be heteroscedastic and unbounded; finite conditional variance is sufficient
for this theorem. It does not imply a bounded target wire representation.

Partition the cube into K=m^d equal grid cells C_j, for an integer m>=1.
Intervals are half-open except their rightmost interval, which includes 1.
Let N_j be the training count and S_j the sum of Y values in C_j. The raw
leaf coefficient is S_j/N_j if N_j>0, and 0 if N_j=0. Route x deterministically
to its grid cell and optionally project that coefficient onto [-B,B]. Denote
the resulting predictor by f_hat_m.

The loss being bounded is **integrated excess squared risk**:

\[
\mathcal R_n(m)=\mathbb E_{\mathrm{training},X}
  [(\widehat f_m(X)-f(X))^2].
\]

Fresh-response prediction MSE equals this excess plus
E[Var(Y|X)]; nonzero observation noise therefore need not disappear. Repeated
tokens or correlated rows from one user cannot be counted as additional iid
pairs without a separate independence argument.

## 2. Finite-sample theorem and proof

Write p=1/K, mu_j=E[f(X)|C_j], a_j=Var(f(X)|C_j), and

\[
A_m=\frac1K\sum_j a_j
   =\mathbb E[(f(X)-\mathbb E[f(X)\mid C(X)])^2].
\]

**Theorem.** The raw and the projected histogram estimators both satisfy

\[
\boxed{\mathcal R_n(m)\le A_m+
\frac{2(\sigma^2+A_m)K}{n+1}+B^2e^{-n/K}},
\qquad A_m\le\frac{L^2d}{m^2}.
\]

**Proof.** A cell has diameter sqrt(d)/m. Its conditional mean lies between
the cell's extreme f values, so a_j<=L^2 d/m^2. This proves the approximation
bound. Let v_j=Var(Y|C_j). Total variance gives
v_j=E[Var(Y|X)|C_j]+a_j<=sigma^2+a_j.

Each marginal N_j is Binomial(n,p). Conditional on N_j=k>0, the k labels in
that cell have mean mu_j and sample-mean variance v_j/k. No independence
between different cell counts is required. For any fitted cell constant theta,
averaging over a new input in that cell gives

\[
\mathbb E[(\theta-f(X))^2\mid X\in C_j]
=a_j+(\theta-\mu_j)^2.
\]

Consequently the unprojected estimator has the exact decomposition

\[
\mathcal R_n(m)=A_m+
\frac1K\sum_j\left[
v_j\,\mathbb E\frac{\mathbf 1_{\{N_j>0\}}}{N_j}
+\mu_j^2(1-p)^n\right].
\]

For an integer k>=1, 1/k<=2/(k+1). Also, by integrating the binomial
generating function,

\[
\mathbb E\frac1{N+1}
=\int_0^1(1-p+pt)^n\,dt
=\frac{1-(1-p)^{n+1}}{(n+1)p}.
\]

Thus E[1_{N>0}/N]<=2/((n+1)p). All cells have this same bound because their
probabilities are equal. Averaging v_j therefore gives sigma^2+A_m, rather
than assuming every cell variance is bounded by that average. Use
|mu_j|<=B and (1-p)^n<=exp(-np) to obtain the displayed risk bound.

Finally, projection onto [-B,B] cannot increase distance to f(x) in that
interval, pointwise. The projected estimator inherits the bound; it is not
being asserted to remain unbiased after projection. The empty coefficient 0
already belongs to that interval. QED.

## 3. An explicit rate and what growing the grid means

Choose m=floor(n^(1/(d+2))). For n>=1 this is at least 1 and lies between
one half and one times n^(1/(d+2)). Put beta=2/(d+2). The theorem implies

\[
\mathcal R_n(m)\le
(4L^2d+2\sigma^2)n^{-\beta}
+8L^2d\,n^{-2\beta}+B^2e^{-n^\beta}.
\]

Hence excess risk tends to zero, with upper rate O(n^(-2/(d+2))) for fixed
d,L,B,sigma. This is an expectation bound, not monotone improvement on every
realized sample, a high-probability admission test, or a novel optimality claim.

The cell basis itself expands: phi_j(x)=1{x in C_j}, and
f_hat=sum_j theta_j phi_j. The squared-error coefficient problem is separable,
with the stated means as minimizers and a deterministic zero tie-break for
empty cells. Basis refinement follows the prescribed grid schedule; it is not
discovered from validation feedback or emergent biological organization.

The exponent deteriorates with dimension because K=m^d. A lower effective
dimension may replace d only if a suitable sufficient representation and its
distribution/regularity conditions are actually supplied or proved. The mere
existence of many Cells does not provide that representation.

At fixed n, more partitions need not help. For f(x)=B and noiseless labels,
this estimator has exact risk B^2(1-1/K)^n, which increases toward B^2 as K
increases. Duplicating old observations also does not increase the independent
sample size used by the theorem.

## 4. Fixed-prior ridge corollary

For a closer connection to the native prior-ridge objective, use a constant
leaf with fixed lambda>0 and prior w0_j in [-B,B]:

\[
\widehat\theta_j=
\frac{S_j+\lambda w_{0j}}{N_j+\lambda}.
\]

This minimizes the **summed**, rather than averaged, within-leaf objective
`sum_i (Y_i-theta)^2 + lambda*(theta-w0_j)^2`.
The prior must be fixed before the current batch, or conditioned on an
independent history under which the new batch remains iid. Otherwise the
noise/prior cross term need not vanish. A fixed penalty on **mean** loss has
a different persistent shrinkage and is not this corollary.

Given N_j=k>0, the squared coefficient error is

\[
\mathbb E[(\widehat\theta_j-\mu_j)^2\mid N_j=k]
=\frac{k v_j+\lambda^2(w_{0j}-\mu_j)^2}{(k+\lambda)^2}
\le\frac{v_j}{k}+\frac{4B^2\lambda^2}{k^2}.
\]

For k>=1, 1/k^2<=6/((k+1)(k+2)). For N~Binomial(n,p),

\[
\mathbb E\frac1{(N+1)(N+2)}
=\frac1{p^2}\int_{1-p}^{1}u^n(1-u)\,du
\le\frac1{(n+1)(n+2)p^2}.
\]

Therefore E[1_{N>0}/N^2]<=6/((n+1)(n+2)p^2). Empty leaves output w0_j,
with squared coefficient error at most 4B^2. The uniform-design ridge bound is

\[
\boxed{\mathcal R_n^{\rm ridge}(m)\le
A_m+\frac{2(\sigma^2+A_m)K}{n+1}
+\frac{24B^2\lambda^2K^2}{(n+1)(n+2)}
+4B^2e^{-n/K}}.
\]

Projection of predictions onto [-B,B] again cannot worsen this bound. Fixed
lambda and the grid schedule above make the additional ridge term
O(n^(-4/(d+2))), so the leading consistency rate remains unchanged. This is
the constant-head special case of the prior-ridge objective; it is not a
consistency theorem for arbitrary native affine heads, learned encoders, or
the complete deployed system.

## 5. Two limited extensions

**Nonuniform stationary inputs.** For any fixed distribution of X on the cube,
keep the Lipschitz and variance assumptions, set D_m=L^2d/m^2, and omit cells
with p_j=0. In cell j, v_j<=sigma^2+D_m and the binomial inverse-count bound
is 2/((n+1)p_j). Weighting by p_j and summing gives a variance contribution
at most 2(sigma^2+D_m)K/(n+1). Moreover,
sum_j p_j exp(-n p_j)<=K/(en), because t exp(-nt)<=1/(en) for n>=1.
The mean estimator with zero empty leaves therefore obeys

\[
\mathcal R_n(m)\le D_m+
\frac{2(\sigma^2+D_m)K}{n+1}+\frac{B^2K}{en}.
\]

The same grid schedule gives the same order upper rate, with a weaker empty
cell term. Risk is under this stationary input law, not on unsupported or
changed distributions. The uniform-design ridge K^2 bound above is not being
asserted for arbitrary p_j.

**Bounded measurable means without a rate.** For uniform X, nested dyadic
grids m=2^r generate the Borel information of the cube. Standard L2 convergence
of conditional expectations gives A_(2^r)->0 for every bounded measurable f.
For completeness, the projection is an L2 contraction; approximate f in L2
by a continuous function, whose within-cell variation tends uniformly to zero,
and apply the triangle inequality. Thus r->infinity and K/n->0 imply
consistency by Section 2, since A_m<=B^2. There is no Lipschitz rate in this
statement. It covers fixed discontinuous scalar or finite-action conditional
means under its assumptions, not nonstationary teachers or missing task labels.

For multiple numeric outputs, apply the scalar theorem coordinatewise and
sum the bounds for total squared error, or average them for mean-coordinate
MSE. Coordinates may have correlated noise; the proof needs independent users,
not independent output coordinates. Use each coordinate's B, L and variance
bound. This is not automatically a guarantee for token cross-entropy,
classification decisions, or long-horizon agent returns.

## 6. Routing, storage, merging, and online refinement

Compute q_l=min(m-1,floor(m*x_l)) and encode these d grid indices as one leaf
index. Deterministic routing and a scalar update cost O(d) arithmetic per
observation; inference costs O(d). Counts and sums use O(K) numeric words,
with O(d) implicit-grid metadata. A count requires O(log n) bits; these word
costs do not promise fixed-precision exact real arithmetic. For a outputs,
leaf statistics use O(aK) words and updates cost O(d+a).

These are direct indexed-grid word-operation bounds. A comparison-only tree
instead has O(d log m) comparison depth, and explicitly materializing its
nodes and edges costs O(K) space. Neither model is a network-latency estimate.

For a common grid/version and disjoint compatible iid samples, merging each
leaf's counts and sums recovers the centralized estimator. Ridge adds the
common prior once after merging. C clients sending dense arrays use O(CK)
scalar words, or O(C(a+1)K) words for a outputs; sparse arrays also need leaf
indices and provenance. This is
an arithmetic construction, not evidence of private sufficient statistics,
independent controllers, authentic sources, or measured WAN throughput.

Coarse parent counts/sums do not determine child counts/sums after a split.
An implementation must replay stored observations, retain finer statistics,
or use fresh samples. One replay construction rebuilds at n_t=2^t using all
n_t pairs: total revisiting work through that stage is O(d*n_t), but retaining
the observations costs O(n_t*d) numeric words in addition to the model.
Alternatively, use independent fresh blocks of sizes 2^t, freeze a new grid
before each block, and keep only that block's running statistics. At completed
stages the last block contains a constant fraction of all observations, so
the same order consistency rate holds under stationarity. This option discards
older data and does not claim to reconstruct all-data sufficient statistics.

Nested dyadic grids may be used for literal tree refinements: take
m=2^floor(log2(n)/(d+2)), which remains within a factor two of the schedule
used in Section 3. The resulting split schedule is still specified in advance.
No timing, communication, or training experiment is added by these derivations.

## 7. Exact arithmetic versus the current native system

The theorem is about ideal numerical observations and exact coefficient
updates. It is not an end-to-end native Q24 consistency result. In particular:

- With exact routing and only scalar coefficient rounding at step Delta,
  nearest rounding followed by projection gives excess squared risk at most
  (sqrt(R_n)+Delta/2)^2. A fixed Delta=2^-24 leaves a possible approximation
  floor; it cannot give a universal zero-error limit for arbitrary real f.
  Input quantization that changes routing requires additional analysis.
- Bounded conditional variance does not make Y fit the native +/-8 Q24
  contract. Clipping targets changes E[Y|X] in general. The theorem projects
  predictions, not labels, and must not silently replace its target by a
  censored one. Native rejection of out-of-range inputs is not such a proof.
- The native 64-feature limit constrains direct input/feature mappings;
  using one global grid-indicator basis also grows feature width with K.
  Separate constant Cells avoid that particular width growth but require
  increasing leaf/router/storage capacity. Fixed circuit/storage caps prevent
  unrestricted K->infinity. The 65,536-row statistics limit also differs from
  the theorem's unrestricted per-cell sample accumulation.
- Proposed native outputs, owner adoption, source authorization, numerical
  evidence, and independent evaluation retain their existing requirements.
  This expectation-risk theorem is not a qualification or publication gate.

The operator interpretation is precise but limited: coefficients in a fixed
basis, and in this prescribed expanding indicator basis, can be fitted without
BP. Learning a useful input representation or operator basis is a separate
problem. The result assumes the relevant information is already present in X,
with stationary independent coverage. It supplies a constructive existence
answer to that restricted question; it does not close the remaining system or
foundation-model conditions in the integrated research report.
