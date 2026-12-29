# Controlled Cell birth in a common state space

## Scope and mathematical state contract

This construction gives sufficient conditions for adding or retiring continuous
Cell state blocks while retaining a common contraction and an explicit tracking
budget. It does not choose useful new representations or establish that more
users create a better foundation model. Those require independent learning and
outcome evidence in addition to the conditions below.

Let each K_i be a nonempty closed convex subset of a Banach space X_i. Fix an
anchor c_i in K_i and a positive scale p_i. Assume
sup_{x_i in K_i} ||x_i-c_i||_i/p_i <= R uniformly in i. Use the common product
K with weighted norm

\[
 \|x-y\|_p=\sup_i\frac{\|x_i-y_i\|_i}{p_i}.
\]

For finitely many Cells this is an ordinary finite product. For a countable
index set use the bounded product relative to the anchors; the uniform radius
makes K complete in this metric. Both old and proposed systems must use the same
coordinate meaning, units, scales and state domain. An unaligned representation
cannot be made compatible by assigning it the same coordinate number.

An old inactive Cell has constant old output c_i, and old active rows do not
depend on its state. Initialize that block at c_i. Its virtual prebirth history
is an explicit initial condition, not an observed trajectory or performed work.
This embeds the old system without changing its active trajectories.

For r separately read state vectors z=(z^1,...,z^r) in K^r, give the input space
the maximum of the r weighted norms. Let U_i and V_i be frozen old and proposed
endpoint maps. Require both endpoint operators to map K^r into K and to have
the same joint gain 0 <= alpha < 1:

\[
 \|\Phi^a(z)-\Phi^a(w)\|_p
 \le \alpha\max_{\ell\le r}\|z^\ell-w^\ell\|_p,
 \qquad a\in\{U,V\}.
\]

The joint assumption is necessary for this argument: a bound on the diagonal
x -> Phi(x,...,x) alone does not control independently stale feature/value reads.
All endpoints, including new wiring into existing Cells, are admitted before
any interpolation. A stable old endpoint alone gives no guarantee for a new one.

## Functional birth theorem

For a fixed version's external gate vector g in [0,1]^I, set

\[
 \Phi^g_i(z)=(1-g_i)U_i(z)+g_i V_i(z),\qquad
 F_g(x)=\Phi^g(x,\ldots,x).
\]

Each output stays in K_i by convexity. For every row,

\[
 \frac{\|\Phi^g_i(z)-\Phi^g_i(w)\|_i}{p_i}
 \le (1-g_i)\alpha\|z-w\|+\ g_i\alpha\|z-w\|
 =\alpha\|z-w\|.
\]

Taking the supremum proves the common joint gain, and hence F_g has gain at
most alpha. Starting at any x^0 in K, synchronous iterations satisfy
||x^{n+1}-x^n||_p <= alpha^n ||x^1-x^0||_p. The geometric tail makes them
Cauchy; completeness and continuity give a fixed point p_g. If p and q are
fixed points, ||p-q|| <= alpha||p-q||, so p=q. This proves existence and
uniqueness without a training or convergence-rate measurement.

Define the endpoint separation on the full mixed-read domain:

\[
 D_i=\sup_{z\in K^r}\frac{\|V_i(z)-U_i(z)\|_i}{p_i}\le 2R.
\]

For two external gate vectors, the exact function metric is

\[
 d(\Phi^g,\Phi^h)
 :=\sup_{z\in K^r}\|\Phi^g(z)-\Phi^h(z)\|_p
 =\sup_i D_i|g_i-h_i|
 \le 2R\|g-h\|_\infty.
\]

The equality follows from homogeneity and interchange of suprema over z and i;
neither supremum needs to be attained. A verified upper bound on each D_i gives
a sufficient admission bound, rather than necessarily the exact metric. At the
fixed points, add and subtract F_g(p_h) to obtain

\[
 \|p_g-p_h\|_p
 \le \frac{d(\Phi^g,\Phi^h)}{1-\alpha}.
\]

Several rows may ramp simultaneously. The state metric uses their maximum
weighted effect, but execution cost must count every evaluated row. The D_i
bounds are valid only for the endpoint pair used to establish them. An endpoint
edit during a ramp must be included in one combined old-to-new function drift.

A gate held fixed for a version may depend on earlier observations. This theorem
is conditional on the actual realized endpoints and gate satisfying the bounds.
A gate computed from the state inside the same evaluation is different: the
product difference has an extra term bounded by D_i Lip(g_i). The alpha bound
above does not apply unless that term is separately admitted.

## Delayed asynchronous tracking during birth

Let complete immutable versions Phi_k all satisfy the same domain and joint
gain, with d(Phi_k,Phi_{k-1}) <= nu. Let p_k be the fixed point of the diagonal
map F_k. Then ||p_k-p_{k-1}||_p <= nu/(1-alpha).

A completed transition k starts from x^k. Every updated coordinate may read
independently aged coordinates from times in [k-D,k] and one complete parameter
version Phi_{k-a}, 0 <= a <= P. Each performed block differs from that old ideal
map by at most epsilon in weighted norm. Publication is atomic for that
transition. Every active block is updated at least once in each H completed
transitions. This includes a retiring block until its final anchor state has
actually been published. A new block starts at its anchor, and coverage starts
as soon as its effective row ceases to be the constant anchor map. Dormancy requires both a
constant anchor map and the stored anchor state, as specified below.

A constant output different from the anchor still activates this obligation.
For example, let U(x)=0, V(x)=d with 0<d<=R and alpha=0. Each ramp map
Phi_g(x)=g*d is constant, but its fixed point moves with g. Leaving the stored
state at zero while excluding the Cell from coverage produces error g*d and
violates the last-update premise. Nonconstancy is therefore the wrong trigger.

A dormant anchor can be treated mathematically as exact no-op updates under
its constant map. This permits the last prebirth anchor value in the argument.
Such virtual updates are never recorded as physical work, independent user
samples or rewarded executions. An arbitrary unrecorded initialization jump
would instead require its own state-error allowance.

Write e_t=||x^t-p_t||_p. For t >= H+D, a coordinate's latest update k satisfies
t-H <= k <= t-1. Every read component at time s is within

\[
 e_s+\frac{D\nu}{1-\alpha}
\]

of the corresponding component of p_k. The joint gain multiplies the maximum
of these terms by alpha. Replacing Phi_k by the executed old complete version
adds at most P nu. Physical approximation adds epsilon. Finally, holding the
coordinate until t adds ||p_t-p_k|| <= H nu/(1-alpha). Therefore

\[
 e_t\le\alpha\max_{t-H-D\le s\le t-1}e_s+C,\quad
 C=\frac{(H+\alpha D)\nu}{1-\alpha}+P\nu+\epsilon.       \tag{1}
\]

This comparison uses complete function versions, not independently mixed old
parameter fields. It requires a joint-domain drift bound even when the diagonal
fixed points themselves move less.

Put L=H+D and Ebar=C/(1-alpha). Choose E0 at least both Ebar and the largest
initial-window error e_0,...,e_{L-1}. The box gives the usable choice
E0=max(2R,Ebar). Then

\[
 e_t\le Ebar+\alpha^{\lfloor t/L\rfloor}(E0-Ebar).       \tag{2}
\]

For alpha=0, use alpha^0=1 and alpha^m=0 for every integer m>=1;
the initial window retains E0 and the first complete window reaches the floor.

To prove this, use the constant E0 on the first block of L times. On each next
block, the preceding L entries are bounded by the preceding block's maximum
and already bounded entries of the current block. Because E0 >= Ebar, these
block bounds are nonincreasing; substitution in (1) gives the next factor alpha.
Induction within and across blocks proves (2). A limiting floor alone is not an
early-time bound, and an independently enclosed terminal error remains a
separate numerical observation.

For nu>0, a sufficient eligibility condition for limiting target E is

\[
 H\le
 \frac{(1-\alpha)^2 E-(1-\alpha)\epsilon}{\nu}
 -\alpha D-P(1-\alpha).                              \tag{3}
\]

A scheduler must satisfy this inequality with an integer H>=1; it is not a
necessary condition for actual convergence. For nu=0 use the floor
epsilon/(1-alpha) directly and retain the transient in (2).

With N active blocks, serial round-robin has H=N; ideal atomic batches of B
blocks have H=ceil(N/B). Thus dimension-independent contraction does not imply
dimension-independent tracking under fixed nonzero drift. Additional users
must provide enough actual scheduling/communication capacity, or the admitted
drift must decrease. Logical batches do not establish physical concurrency,
and no finite uniform H covers infinitely many active nonanchor Cells on finitely
many serial workers.

## Integer implementation and cost

The theorem mixes functions, not raw network weights. If stored Q24 gate words
represent exact g_i=word_i/Q, an implementation that evaluates both endpoints
with error epsilon_0 and then rounds their convex combination has the bound

\[
 \epsilon_{\rm birth}\le\epsilon_0+\epsilon_{\rm mix}.
\]

For scalar coordinates of unit scale and nearest rounding,
epsilon_mix <= 1/(2Q). Starting from epsilon_0=5/(4Q) gives 7/(4Q), not 5/(4Q).
Gate quantization relative to a different intended real gate would add
D_i |g_i-g_i^{intended}|; it is absent only when the stored word defines the
version's intended function. A fused or differently factorized execution needs
its own operation-by-operation bound.

Both old and new endpoint evaluations may be needed during a functional ramp.
Their CPU, communication, memory and retained state costs are real. This
construction is neither a free Cell birth nor a proof of faster training.
It applies to continuous neural state. It does not interpolate permissions,
effects, action IDs, tool calls, membership or consensus authority.

For a concrete counterexample to raw-weight interpolation, take scalar
two-layer linear networks with weight pairs (4,1/16) and (1/16,4). Both endpoint
functions are x/4. Their midpoint weights are (65/32,65/32), whose product is

\[
 4225/1024>1.
\]

The midpoint ceases to map [-1,1] into itself and is not a contraction, although
the functional convex blend remains x/4. No hidden assumption identifies these
two kinds of interpolation.

## Retirement, ownership and learning

Retirement uses an admitted endpoint that removes the affected dependencies
from other rows and makes the retired row constant at its anchor. Reversing
only the retired Cell's own gate does not remove incoming references elsewhere.

Reaching a constant-map endpoint does not itself reset stored state. Retain
the retiring block's H-coverage obligation until a recorded, successful final
publication places it at the exact anchor. That update must use the current
constant version, or an explicitly admitted reset with the same owner/version
fence. An old delayed parameter version may still produce a nonanchor output.
Only after the actual anchor publication may subsequent dormant updates be
treated as virtual no-ops. The final update has real execution and retention
cost; it cannot be credited merely because the gate reached its endpoint.

For example, a single Cell can have old map U(x)=x/2, stored x=1/2, and proposed
constant map V(x)=0. Switching the map to V while dropping the Cell from coverage
leaves stored x=1/2 forever, although the new fixed point is zero. The last-update
premise of (1) then fails. One actual current-map update gives x=0; an old-map
update gives x=1/4 and does not complete retirement. This example separates
function-version publication, state publication and physical reclamation.

Retain identity tombstones, needed histories and old version storage until
all readers and in-flight operations have quiesced under actual owner/version
checks. Waiting H+D+P logical transitions alone cannot prove memory safety when
an in-flight reader has unbounded lifetime. A late publication must revalidate
its epoch/version. HIA's typed ownership and runtime publication contract are
separate obligations from the numerical proof.

The construction supplies a route for stable insertion after an external
proposal. It does not infer a useful new Cell from an output pair, identify
unknown internal teacher states, or establish representation learning without
BP. Useful specialization, structural selection, temporal credit, global NDU,
independent held-out utility and the cost of coordinated learning remain
separate acceptance requirements. An exact affine reference below validates
this construction's arithmetic on a finite example; it is not a foundation
model or a live distributed training system.
