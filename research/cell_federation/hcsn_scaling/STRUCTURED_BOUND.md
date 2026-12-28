# Convex routing: a dimension-independent bound with explicit clock costs

This is a new mathematical analysis and a future protocol, separate from the
completed four-cell experiment. That experiment keeps its registered alpha=69/80,
H=4, D=2, P_age=2 and its original drift threshold. Its data do not constitute
prospective evidence for the new alpha=3/4 profile described here.

## 1. Shared coordinates and frozen operators

Let every cell use the same coordinate meaning, center c, positive coordinate
weights w and box C0=c+product_r[-R*w_r,R*w_r]. Use the weighted maximum norm
within each cell and the maximum of that norm across cells. Different latent
representations require an independently verified alignment; matching dimensions
or coordinate labels alone do not establish meaningful communication.

Suppose every frozen local operator T_i maps C0 into C0 and has Lipschitz constant
at most alpha=3/4 in that same norm. Let W have nonnegative rows summing exactly
to one. During one frozen-map evaluation, W is fixed. Define

\[
F_i(x)=T_i\!\left(\sum_{j=1}^{N}W_{ij}x_j\right).
\]

Convexity keeps the mixed input inside C0. For two complete states x,y,

\[
\left\|\sum_j W_{ij}(x_j-y_j)\right\|_w
 \le \sum_jW_{ij}\|x_j-y_j\|_w
 \le \|x-y\|_{w,\infty}.
\]

Consequently every F_W has Lipschitz constant at most 3/4, independently of N.
The assertion is uniform over all frozen stochastic W, not just one routing
matrix. It does not require summing mutually incompatible entrywise maxima of
the self edge and all potential peer edges. The four-cell common-A envelope is
still a valid, more conservative certificate for its registered experiment.

For finite N, the common closed product domain is complete, so each such ideal
map has a unique fixed point. Robust physical domain margins must additionally
cover implementation error. The rounded Q24 map itself need not be a strict
contraction: the certificate tracks the ideal unrounded map with bounded error.

## 2. Combined local-operator and routing drift

For two versions theta,W and theta',W', define

\[
\delta_{\theta,i}=\sup_{z\in C0}
 \|T_{\theta_i'}(z)-T_{\theta_i}(z)\|_w.
\]

Because each difference row W'_i-W_i sums to zero, its action on the common
center cancels. Splitting the change in either order gives

\[
\nu \le \max_i\left[
 \delta_{\theta,i}
 +\min(\alpha_i,\alpha_i')R\|W_i'-W_i\|_1
 \right]
 \le \max_i\delta_{\theta,i}+\tfrac34R\max_i\|W_i'-W_i\|_1.
\]

For affine local maps T_i(c+y)=c+M_i*y+d_i, the exact local drift is

\[
\delta_{\theta,i}=\max_r
 \frac{|\Delta d_{i,r}|+R\sum_s|\Delta M_{i,rs}|w_s}{w_r}.
\]

Actual prepared/quantized coefficients must be used. A small preactivation or
Euclidean weight change is not, by itself, a bound on this operator difference.
A full affine support-function calculation can give a smaller exact global
drift than the composition bound above.

A self-to-peer transfer delta has row L1 change 2*delta. At R=1/2 its routing
contribution is at most (3/4)*delta. Editing several different rows in a single
batch takes their maximum in this norm. Several edits within the same row must
be aggregated from the last completed endpoint. Separate passing proposals do
not each receive a fresh transition budget.

## 3. Asynchronous states and old parameter/topology versions

Each updated block may assemble its own virtual read vector from different
historical coordinate times. The product domain ensures this assembled vector
still belongs to C0^N. Every read must be at most D completed global transitions
old, every executed full map at most P_age transitions old, and every block must
be updated at least once in each H-transition coverage window.

Let p_k be the fixed point of logical F_k, e_k=||x_k-p_k||, and assume every
adjacent exposed map differs by at most nu on the entire domain. Contraction
gives ||p_(k+1)-p_k|| <= nu/(1-alpha). At an update made at time tau, aged reads
are therefore within

\[
\max_{\tau-D\le s\le\tau}e_s+D\nu/(1-\alpha)
\]

of p_tau. Replacing the executed old map by F_tau costs at most P_age*nu.
Physical update error costs at most epsilon. For a coordinate's latest update
before t, fairness gives t-H <= tau < t; comparing p_tau with p_t costs at most
H*nu/(1-alpha). Hence, for t>=H+D,

\[
e_t \le \alpha\max_{t-H-D\le s<t}e_s+
 \frac{(H+\alpha D)\nu}{1-\alpha}+\epsilon+P_{\rm age}\nu.
\]

This is a pathwise argument. Adaptive selection of frozen endpoints is allowed
when the full domain, gain, drift and clock conditions are checked each time.
It does not assert that a future unverified edit will satisfy those conditions.

The resulting asymptotic error floor and sufficient admission threshold are

\[
E_{\rm floor}=\frac{(H+\alpha D)\nu}{(1-\alpha)^2}
             +\frac{\epsilon+P_{\rm age}\nu}{1-\alpha},
\qquad
\nu_{\max}=\frac{(1-\alpha)^2E-(1-\alpha)\epsilon}
 {H+\alpha D+P_{\rm age}(1-\alpha)}.
\]

A negative numerator is infeasible. Initial transient error remains part of the
record. The theorem gives a delayed-window contraction of excess above E and a
limsup bound on a continuing valid execution; it is not an all-time E guarantee
from arbitrary initial states or a proof that failed workers will make progress.

## 4. Q24 implementation error stays independent of N

With integer peer words summing exactly to Q, every mixed numerator is at most
Q^2 for inputs in [0,Q]. All partial sums are nonnegative and at most that total.
Exact accumulation followed by nearest-half-up therefore incurs at most 1/(2Q)
per coordinate independently of the number of peers. Existing native local
rounding adds at most 1/(2Q). For the actual w=(1,1) profile the combined error is

\[
\epsilon_{\rm actual}\le (3/4)/(2Q)+1/(2Q)=7/(8Q).
\]

The proposed scalable profile keeps the conservative epsilon=1/Q. For other
coordinate weights or grids, first express mixer and local errors in the common
weighted norm and use alpha*epsilon_mix+epsilon_local. A floating-point or
distributed summation implementation needs its own accumulation-error bound.

## 5. Cell count moves the bottleneck into coverage and freshness

For alpha=3/4, E=1/16, epsilon=1/Q, Q=2^24 and D=P_age=2,

\[
\kappa=(1-\alpha)^2E-(1-\alpha)\epsilon
      =262143/67108864,\qquad
\nu_{\max}(H)=\kappa/(H+2).
\]

A serial round robin has H=N, so its drift budget is O(1/N). The sufficient
worst-case single-edge transfer delta=1/4096 fits this profile through N=19;
that uniform sufficient bound fails from N=20. This is a worst-case certificate,
not a claim that every weaker individual operator must reject every such edit.

If a completed transition atomically publishes a batch of B blocks, a round
robin can have H=ceil(N/B). Holding H fixed requires B to grow proportionally
with N. A serial calculation hidden inside a large atomic batch can have the
same logical H while consuming O(B) work and wall time. A speedup requires
measured resources, actual overlap, communication, straggler and journal costs.

Every block in one batch must use declared immutable pre-batch read histories
and a verified frozen endpoint. Intermediate state/map publication, or reading
another block's uncommitted newly computed output, cannot be relabeled as the
same batch protocol. A failed partial batch must retain all returns and avoid
publishing a successful whole-batch receipt.

Increasing D or P_age also reduces the drift budget. Constant coverage does not
remove network freshness limits. Generation labels, worker count, or a renamed
clock do not prove any of these bounds. With finite B, a uniform finite H cannot
cover infinitely many active cells. No wall-time scaling claim follows from the
dimension-independent Lipschitz constant alone.

## 6. Two boundaries relevant to autonomous circuits

First, a stochastic row that is recomputed as a function of the state inside the
map is a different operator. Consider scalar states in [0,1], T(z)=3z/4+1/8,
and a routing row that selects peer 0 when x_0>=1/2, otherwise peer 1.
For x=(1/2+h,0), y=(1/2-h,0), both routing rows are stochastic, but output
difference is 3/8+3h/4 while input distance is 2h. The ratio diverges as h->0.
Thus convex rows alone do not certify state-dependent attention/gating.

If max_i||W_i(x)-W_i(y)||_1 <= L_W*||x-y||, a sufficient mixer bound is
1+R*L_W and a sufficient full-map bound is alpha*(1+R*L_W). At R=1/2 and
alpha=3/4, strict contraction requires L_W<2/3 under this particular bound.
Capturing a state-selected W_k, then freezing it for the admitted map and
checking its transition drift, remains covered by the pathwise result above.

Second, changing N changes the state space. Applying the drift theorem across
births requires a common embedding, compatible coordinates, initial state and
history, and an admitted activation transition. A fixed capacity with explicitly
defined inactive slots is one possible setup; it still needs a verified
activation protocol. Abrupt arbitrary resets or insertion of fresh high-error
cells are not certified. Repeatedly adding such cells can keep global maximum
error large even while every previously existing cell converges.

Convex communication and contraction establish stability of a typed operator
family. Acquiring useful semantic circuits requires separate trajectory
provenance, representation alignment, training and prospective utility evidence.

## 7. Evidence status

The completed four-cell native run is governed by the earlier protocol and
source hashes. This note proves a conditional general-N mathematical bound.
NEXT_PROTOCOL.json declares a separate finite scaling experiment that has not
yet executed. Neither record is a prospective performance or learning result
for the other.
