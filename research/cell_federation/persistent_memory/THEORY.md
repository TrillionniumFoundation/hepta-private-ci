# Versioned parameter memory in a contractive Cell circuit

This construction separates a persistent, versioned parameter memory from the
fast state of a Cell circuit. It connects the existing HMCELL3/Q12 model port to
the functional drift variable used by the HCSN tracking result. Its first
implementation target is an exact output bound for a frozen-feature head edit.

## 1. Existing interfaces and the composition to establish

The native [memory model](../../../codex-rs/hepta-neuron/src/memory_model.rs)
loads immutable integer tensors, checks a selected manifest and computes a
hard-tanh feature map followed by integer output logits. The separate
[memory-cell-v6](../../../qualification/memory-cell-v6/native/INTEGRATION.md)
qualification uses a floating-point MLP and still needs a compatible export and
production owner adapter. These are distinct formats and execution paths.

The [HCSN tracking theorem](../hcsn_state_router/NATIVE_TRACKING.md) uses a bound
nu on the change of the complete mathematical update, uniformly over the two
separately aged value and feature vectors. A parameter norm, finite predictions,
or a current-state diagonal check does not supply that bound. The adapter must
establish how memory outputs affect the update.

## 2. Retention in a common contracting fast state

Let X be an invariant subset of a normed space. Fix a common future input and
memory-version sequence. Suppose every corresponding fast-state map satisfies

\[
 \|F_t(x)-F_t(y)\|\leq\alpha\|x-y\|,\qquad 0\leq\alpha<1.
\]

Allow two numerical executions with per-step perturbations of norm at most
epsilon, and require both numerical trajectories to stay in X. A suitable
nonexpansive projection or a contraction bound on a larger containing domain
can supply that condition; ideal-map invariance alone cannot. If their initial
separation is d0, then

\[
 d_t\leq\alpha^t d_0+
       \frac{2\epsilon(1-\alpha^t)}{1-\alpha}.                 \tag{1}
\]

Proof: subtract the two updates and apply the triangle inequality to obtain
d_(t+1) <= alpha d_t + 2 epsilon. Induction sums the geometric series.

If the shared readout score R_t is L-Lipschitz, distinguishing an earlier bit
with margins at least +gamma and -gamma requires

\[
 2\gamma\leq L\left[
   \alpha^t d_0+\frac{2\epsilon(1-\alpha^t)}{1-\alpha}
 \right].                                                    \tag{2}
\]

Apply the Lipschitz inequality to the two required scores to prove (2).
For 0<alpha<1, put b=2 epsilon/(1-alpha). If d0>b and 2 gamma/L>b,
equation (2) bounds the possible retention horizon by

\[
 t\leq
 \frac{\log((2\gamma/L-b)/(d_0-b))}{\log\alpha}
\]

when that ratio is in (0,1]. If the upper bound is already below the required
separation, the margin is impossible at that time. Handle L=0 or alpha=0
directly using (2).

The assumptions matter. In infinite precision, thresholding the continuous
score R(x)=x distinguishes x_t=+alpha^t from x_t=-alpha^t forever while the
score margin tends to zero. The discontinuous sign function is not the
L-Lipschitz score used in (2).
Quantization need not erase every initial bit either: with Q=2^24 and
alpha=27/32, nearest-half-up rounding makes both 0 and 1/Q fixed points of
x -> round_Q(alpha*x). This fits (1) with epsilon=1/(2Q) and refutes exact
universal forgetting inferred only from contraction of the real-valued map.

Common future inputs include every route and version supplied to the fast
state. A transcript, an addressable memory or a changed parameter version can
carry the earlier information outside the state covered by (1).

## 3. Conditional contraction with persistent memory

For each allowed memory version m, assume F_m is an alpha-contraction on a
common nonempty complete invariant domain, and let z_m be its fixed point.
The hold update H(x,m)=(F_m(x),m) has distinct fixed points (z_m,m) for distinct
memory versions. A strict contraction under a genuine metric on the whole
joint space cannot have these multiple fixed points. Strict contraction
within each fixed-memory fiber remains valid.

If two versions satisfy

\[
 \sup_{x\in X}\|F_{m'}(x)-F_m(x)\|\leq\sigma,
\]

then

\[
 \|z_{m'}-z_m\|\leq\sigma/(1-\alpha).                         \tag{3}
\]

Insert F_m(z_(m')) between F_(m')(z_(m')) and F_m(z_m) to obtain
d <= sigma + alpha*d; rearrange. Equality holds for
F_m(x)=alpha*x+(1-alpha)*m.

A persistent memory supplies non-decaying information while the fast state is
stable conditional on the version. Selection, source freshness, addressing,
capacity and task quality remain obligations of the memory and learning owners.

## 4. Exact HMCELL3 head-edit bound

Let q=4096. With the first layer frozen, the actual integer hidden vector
h(x) has coordinates in [-q,q], and its appended bias coordinate equals q.
The output matrix V contains signed 16-bit integers. Raw output k is

\[
 \ell_k(x)=\sum_{j=0}^{H}h_j(x)V_{jk}.
\]

For another valid artifact with identical dimensions and exactly identical
first-layer words, define

\[
 B_k=q\sum_{j=0}^{H}|V'_{jk}-V_{jk}|.                         \tag{4}
\]

Every valid Q12 feature vector satisfies |ell'_k-ell_k|<=B_k.
Both executions have exactly the same hidden integer vector, including its
rounding and saturation. Subtract the output dot products and apply |h_j|<=q
term by term. Equation (4) needs no floating-point conversion.

The native port clips raw logits to [-8Q,8Q], Q=2^24, and pads the drive to
max(output_bits,5). Clipping is 1-Lipschitz and has range diameter 16Q. Hence
the actual drive has coordinatewise bound

\[
 D_k=\min(B_k,16Q),                                          \tag{5}
\]

with zero bounds for padded coordinates. This port's identically zero temporal
prediction vector has zero edit difference.

Hidden width is at most 1024 and each word difference at most 65535.
Every sum in (4) is therefore bounded by 4096*1025*65535, below 2^39.
The existing artifact limits keep both this calculation and the native dot
products inside signed 64-bit arithmetic. Subtract after widening each i16
word to i64; the difference 65535 cannot be represented in i16. The comparison
binds source and candidate artifact digests, the existing Q12 quantization
profile, and a separate drive-profile digest for clipping, padding and the
zero prediction head. The latter semantics were absent from the original Q12
profile. The consuming owner also binds the actual model-port implementation.
The API rejects a shape change or a first-layer word change.

The condition is identical encoded features. This calculation does not validate
a new encoder, preprocessor, source set or serving manifest. The consuming owner
must check those identities and recompute from its admitted artifact bytes.
The returned value assesses a numerical proposal and grants no authority.

Thresholded labels require margins: |ell_k(x)|>B_k ensures that the sign and
decoded bit cannot change. Without that strict margin, even a one-word bias
edit can flip a bit near zero. A logit drift bound is not a guarantee of
identical semantic labels.

## 5. Conversion to the Circuit map-drift budget

Use the unweighted infinity norm throughout this composition, exactly as in
NATIVE_TRACKING.md. Its alpha=27/32, initial bound, Q24 domain and target 1/16
cannot be combined with an unspecified weighted norm.

Write the full two-input update as Psi_theta(u,v;d), where theta contains the
other circuit parameters and d is the real-valued memory drive. Suppose, over
all admitted u,v,d,d', the actual selected theta has a uniform gain

\[
 \|\Psi_\theta(u,v;d')-\Psi_\theta(u,v;d)\|_\infty
 \leq\kappa_\theta\|d'-d\|_\infty.
\]

For the same encoded features, decoding drive words by Q=2^24 gives

\[
 \nu_{\rm memory}\leq\kappa_\theta\max_kD_k/Q.                \tag{6}
\]

The gain must cover the complete separately aged value and feature vectors.
If selection or routing changes with memory or state, the bound must include
that change. A fixed selection with the same encoded features supplies the
head comparison; a different selection cannot reuse it without a joint bound.
A memory gain does not establish state contraction, domain invariance, or
physical rounding bounds. Those conditions remain required separately.

For simultaneous memory and other-parameter edits, the triangle inequality
must follow one complete comparison path. For example, use

\[
\begin{split}
 &\|\Psi_{\theta'}(u,v;d_{m'})-\Psi_\theta(u,v;d_m)\|_\infty\\
 &\leq\|\Psi_{\theta'}(u,v;d_{m'})-\Psi_{\theta'}(u,v;d_m)\|_\infty
       +\|\Psi_{\theta'}(u,v;d_m)-\Psi_\theta(u,v;d_m)\|_\infty .
\end{split}
\]

Here the memory gain must hold at theta', and the other-edit bound must hold
at the old drive d_m, uniformly over the same full domain. Alternatively,
use the reverse path or gains uniform over the whole admitted parameter
family. These conditions give nu_total<=nu_memory+nu_other.

Individually measured old-anchor changes are insufficient: the constant map
F_(a,d)(x)=a*d contracts with factor zero. At (a,d)=(0,0), either isolated change
a:0->1 or d:0->1 has zero drift, while changing both has drift one. The old
zero gain in d does not apply at the new a.

Admission assesses the aggregate complete-map change from the last completed
active version. Multiple staged edits before one transition share that anchor
and cannot each claim a fresh budget.

In HCSN notation nu is map drift, while fixed-point drift is at most
nu/(1-alpha). The retained envelope for coverage H, input delay D_age,
parameter delay P and rounding epsilon uses

\[
 C_H=\frac{(H+\alpha D_{\rm age})\nu_{\rm total}}{1-\alpha}
      +P\nu_{\rm total}+\epsilon.
\]

The finite envelope and terminal check in NATIVE_TRACKING.md retain their
original domain, schedule, physical rounding and initial transient. The new
memory bound does not reduce those allowances.

## 6. Function-level adoption ramps over both input histories

Let C be the common convex invariant state domain. Suppose the two complete
maps Phi0,Phi1:C x C -> C are alpha-Lipschitz under the product infinity norm:
max(||u-u'||_infinity,||v-v'||_infinity). For an externally fixed transition
gate g in [0,1], put Phi_g=(1-g)Phi0+g Phi1. Convexity preserves C, and the
triangle inequality gives the same alpha bound. The diagonal fast-state map
F_g(x)=Phi_g(x,x) is therefore also an alpha-contraction.

Let D_full bound the supremum over the complete C x C domain. Then

\[
 \sup_{u,v\in C}\|\Phi_{g'}(u,v)-\Phi_g(u,v)\|_\infty
 \leq |g'-g|D_{\rm full},\quad
 D_{\rm full}\geq\sup_{u,v\in C}\|\Phi_1(u,v)-\Phi_0(u,v)\|_\infty . \tag{7}
\]

A diagonal difference cannot replace D_full. On C=[0,1], take
Phi0(u,v)=a*u and Phi1(u,v)=a*v, with 0<a<1. Both satisfy the common product
Lipschitz bound and have identical diagonal map a*x. Their diagonal drift
is zero, but their full two-input difference has supremum a.

For D_full>0 and a positive budget assigned entirely to this edit, K equal
steps with K>=ceil(D_full/nu_budget) suffice. When D_full is the exact
positive supremum and g moves monotonically from zero to one, summing its
increments gives the same necessary lower bound. An upper bound on D_full
supplies only a sufficient schedule. When the exact full difference is zero,
a direct functionally identical switch is allowed by this numerical condition.

Equation (7) blends functions. Raw-parameter averaging in arbitrary nonlinear
Cells need not realize that blend. A state-dependent gate contributes an
additional Lipschitz term. Quantized execution needs its own rounding
allowance, and evaluating both endpoints has an actual cost. In the head-only
case, construct integer candidates and assess each actual candidate using
(4)-(6); real-valued interpolation cannot substitute for checking the
represented integer differences.

## 7. Revocation and residual fast state

A source revocation is not an ordinary low-drift semantic revision. For
F_m(x)=alpha*x+(1-alpha)*m with 0<alpha<1 and nonzero m_old, replacing m_old
by zero from initial
state x0=m_old leaves x_t=alpha^t*m_old. Its influence is nonzero at every finite
time in exact arithmetic.

A strict requirement to exclude that source therefore needs the consuming
lifecycle to block the affected read path and establish clean fast state and
memory artifacts from the remaining authorized inputs before resuming. In the
asynchronous circuit this includes value and feature histories, retained
parameter versions, active/staged versions, selected-memory caches, and every
in-flight result that could publish afterward. Clear or rebuild the affected
state and fence old publications, or provide a separate exclusion proof.
Resetting only the current vector allows an old historical slot to reintroduce
the source. Retained audit evidence can remain separately inaccessible to the
active read path.

Publishing a new digest alone does not establish exclusion. A head-only edit
with a frozen first layer cannot claim to remove source dependence retained
in that layer. Approximate influence guarantees require a specified tolerance
and proof. The affine tail above is an exact-arithmetic counterexample, not a
claim about every quantized trajectory. The numerical bound neither deletes
a source nor authenticates its lifecycle.

## 8. Implementation and research implications

The head-difference loop needs O(H*output_bits) integer differences and
additions. The actual comparison also checks all (input_dimension+1)*H
first-layer words, so its worst-case time is O(input_dimension*H +
H*output_bits). Artifact parsing and complete-byte digesting have their own
linear input-byte costs. The comparison allocates O(output_bits) bound words
in addition to the already owned artifacts. It can screen a closed-form edit
candidate without backpropagation or query enumeration. Finding a useful candidate, retaining other tasks, learning the
first-layer representation and charging complete costs are further tasks.
The operation count alone establishes no total training-time advantage.

HIA can express this bounded integer loop and preserve Q12/Q24 arithmetic.
The existing Rust port provides a concrete reference contract; an HIA version
still needs complete lowering, arithmetic and caller-equivalence evidence.

Related fading-memory analysis appears in
[Miller and Hardt, ICLR 2019](https://openreview.net/forum?id=Hygxb2CqKm)
([author manuscript](https://arxiv.org/abs/1805.10369)).
Input-dependent retention in
[Gu and Dao, COLM 2024](https://openreview.net/forum?id=tEYskw1VY2)
([author manuscript](https://arxiv.org/html/2312.00752v2))
motivates separating retention decisions from a single uniform contraction
requirement. Equations (1)-(7) above give the explicit derivations used here;
those publications do not qualify this repository's implementation.
