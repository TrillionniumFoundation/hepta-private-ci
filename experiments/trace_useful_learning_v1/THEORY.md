# Trace learning, compatible Cell heads, and useful-update evaluation

Research derivation, 2026-12-14. Source anchor: `hepta-private-ci`
`7f467abbd6d64bf4c939010d2f0863499f3fd09c`. This note supplies mathematical
conditions and a reproducible algebra check. It does not report a foundation-model
training run, a distributed deployment, or a measured training speedup.

## 1. The executable boundary already present

[`HeadStatisticsV1`](../../codex-rs/hepta-neuron/src/head_learning_contract.rs)
stores **unit-weight, unregularized Q48 integer moments** from Q24 features and
Q24 action targets. It appends a constant Q24(1) bias feature. Its supported bounds
are 1–64 input features, 1–16 action targets, and 1–65,536 distinct sample IDs.
Features and targets lie in [-8, 8] after decoding. The largest absolute moment
sum is bounded by `2^16 * (8 * 2^24)^2 = 2^70`, below signed i128 capacity.

The contract binds encoder, feature schema, normalization, target units,
objective, prior, generation, and action IDs. `merge_exact` requires identical
contracts; `merge_permuted` permits an explicitly checked action permutation.
Neither operation translates hidden-state spaces or changes target units. Sample
IDs prevent exact ID reuse in these objects; they do not authenticate a source,
establish semantic deduplication, or prove authorization to train on a trace.

The source anchor accumulates and merges moments without specifying a universal
ridge prior. In particular, `prior_digest` pins a declaration rather than
supplying a numeric regularizer. The original contract tests use one declaration
with an unregularized bias. The weighted/RLS equations below are a
**derived extension**, not additional behavior of the V1 wire contract.
The companion native solver added in this work chooses an explicit, separately
bound ridge objective with a positive prior on **all** coefficients including
bias; its numerical verification is derived below.

[`CellHeadV1`](../../codex-rs/hepta-neuron/src/cell_head.rs) is an immutable affine
Q24 head. Its action rows are followed by separate value and uncertainty rows;
the statistics above cover action targets only. Evaluation uses checked integer
arithmetic, division truncated toward zero, and rejection of out-of-range
outputs. A real-valued least-squares optimum is therefore a candidate for this
runtime, not an exact optimum of its quantized, bounded deployment behavior.

## 2. What is observed and what is learned

Let an observable trajectory be

\[
\tau=(o_0,a_0,o_1,a_1,\ldots,o_T,r),
\]

where observations contain only available inputs, visible responses, tool results,
and declared context. The target agent may have inaccessible memory, state,
weights, sampling probabilities, or internal reasoning. A trace learner can fit
the observable conditional action law. It cannot infer those hidden quantities
uniquely from the record. Hidden reasoning is not required for action imitation.
If only final responses are recorded, intermediate actions are also unobserved.

The first implementation should train on typed observations and outcomes with
known provenance, an immutable encoding contract, and task-level evaluation.
Imitating a successful-looking answer alone does not establish task success.
Unknown teacher action probabilities also prevent treating ordinary recorded
actions as an unbiased importance-weighted policy-gradient dataset.

**Closed-loop distribution shift.** If a student makes a per-step disagreement
with probability at most epsilon on teacher-induced states, its probability of
having disagreed by step t is at most t epsilon by a union bound. With per-step
cost in [0,1], summing the possible subsequent excess costs gives an
O(T^2 epsilon) worst-case bound. Once the student visits new states, its original
teacher-distribution error no longer controls those states. DAgger addresses
this issue by collecting feedback on learner-visited states, under its stated
no-regret and task assumptions [R1]. Shadow observation is useful initial data;
closed-loop correction and task outcomes are a separate requirement.

**Off-support non-identifiability.** Consider two teacher policies that agree on
every recorded history but choose opposite correct actions at an unseen history.
Any learner seeing the same records has the same information in both worlds.
For an equally likely choice between the worlds, its expected error at that
history is at least 1/2. More copies of the old records do not remove this
ambiguity. Thus neither user count nor teacher count implies universal recovery
of all teachers' strengths. Coverage, identifiable observations, and adequate
student capacity are necessary.

## 3. Proposition 1: exact compatible-head aggregation and local solving

Write Q=2^24, x_q in Z^d, y_q in Z^m, and z_q=(x_q,Q).
Let z=z_q/Q and y=y_q/Q. The existing V1 moments decode as

\[
G=Q^{-2}\sum_i z_{q,i}z_{q,i}^{\top}=\sum_i z_i z_i^{\top},\qquad
H=Q^{-2}\sum_i y_{q,i}z_{q,i}^{\top}=\sum_i y_i z_i^{\top}.
\]

Let W be an m by (d+1) real-valued affine head, W0 a fixed prior head,
and R a symmetric positive-semidefinite prior matrix. Define

\[
L(W)=\sum_i\|y_i-Wz_i\|_2^2+
\operatorname{tr}((W-W_0)R(W-W_0)^\top).
\]

**Claim.** If A=G+R is positive definite, the unique minimizer is

\[
W_*=(H+W_0R)(G+R)^{-1}. \tag{1}
\]

For disjoint client row sets with the same contract, summing their unregularized
moments and adding R **once** produces exactly the centralized minimizer.
Explicitly permuting action-major H rows is valid when the action identities and
all other semantic pins agree. Averaging independently fitted W values is not
an equivalent aggregation rule.

**Proof.** Differentiation gives
`grad L = 2 W(G+R) - 2(H+W0 R)`. A positive-definite A makes the Hessian
positive definite on each output row, so its only stationary point is (1).
Outer products sum additively over disjoint rows; action permutations act only
on the output index. The centralized objective therefore has exactly the same
G, H, and single prior after the prescribed merge. This is an algebraic claim,
not a claim that any supplied targets are true or any representation is useful.

For R=diag(lambda,...,lambda,0), lambda>0, any nonempty batch makes A positive
definite. Indeed, for v=(u,b),
`v^T A v = lambda ||u||^2 + sum_i (u^T x_i + b)^2` vanishes only when
u=0 and b=0. An unregularized bias consequently does not need an invented
positive bias penalty, but the empty prior R is singular.

### Exact counterexample to mean weights

Use one feature, a free bias, lambda=1, W0=0, and equal client sample counts.
Client A observes x=(-1,1), y=(-1,1), and fits slope 2/3. Client B observes
x=(-2,2), y=(-4,4), and fits slope 16/9. Both biases are zero.
The mean slope is 11/9, while pooling unregularized moments gives slope
18/11. The absolute difference is 41/99. All these inputs are exactly
representable within the V1 Q24 bounds. Adding a prior at every client and then
summing it also changes the global objective unless that split is intentional.

### Derived weighted RLS extension

For nonnegative real sample weights w_i, replace G,H by
`sum w_i z_i z_i^T` and `sum w_i y_i z_i^T`. Once A_t is positive definite,
let P_t=A_t^-1. With a new sample (z,y,w),

\[
k=\frac{wP_tz}{1+wz^\top P_tz},\quad
W_{t+1}=W_t+(y-W_tz)k^\top,\quad
P_{t+1}=P_t-\frac{wP_tzz^\top P_t}{1+wz^\top P_tz}. \tag{2}
\]

**Proof.** Sherman–Morrison applied to `A_t+w z z^T` gives the last equation.
Substituting it into `(H_t+W0 R+w y z^T) P_{t+1}` gives the middle equation.
Since P_t is positive definite and w>=0, the denominator is at least one.
For a singular unregularized-bias prior, initialize from a nonempty valid batch,
not `inverse(R)`. For a positive-definite prior one may initialize P0=R^-1
and W=W0. Fractional weights, forgetting factors, and their encoding need a
new declared contract; V1 rows are unit-weight.

Equation (2) needs no reverse pass through a frozen encoder. For effective width
p=d+1 and m outputs, its update costs O(p^2+mp), memory O(p^2+mp), plus the
encoder's forward cost. Dense batch solving costs O(p^3+mp^2) after moment
formation. A fixed projected basis of rank r substitutes r for p, but encoding
and the projection still cost work. A large vocabulary output head can make m
large. In finite precision, inverse recursions can drift; a Cholesky or QR
factorization of trusted accumulated moments is a useful independent check.

These bounds do not assert an advantage over a well-tuned SGD/Adam kernel.
The comparison must charge encoding, covariance formation, factorization,
validation, transfer, and memory, and must compare equal target loss. If the
encoder changes, old moments generally become invalid. A declared invertible
basis change can transform moments; an arbitrary new encoder requires new
features or replay. Sufficient statistics are not automatically private.

### Exact Q72 residual and a posteriori objective gap

For the companion [native ridge solver](../../codex-rs/hepta-neuron/src/head_ridge.rs),
let C be the decoded quantized candidate, P its decoded prior, and lambda>0
the ridge coefficient applied to every coordinate, including bias. Its objective
has no factor 1/2:

\[
F(C)=\sum_i\|Cz_i-y_i\|_2^2+\lambda\|C-P\|_F^2,
\quad A=G+\lambda I,
\quad R=CA-(H+\lambda P).
\]

If C* is the exact real-valued minimizer, then R=(C-C*)A. Completing the square
and substituting that identity gives

\[
F(C)-F(C_*)=\operatorname{tr}((C-C_*)A(C-C_*)^\top)
=\operatorname{tr}(RA^{-1}R^\top)
\le \|R\|_F^2/\lambda. \tag{2a}
\]

There is no extra factor of 2 or 1/2 in (2a); the gradient itself is 2R.
Let w_q=Q C, p_q=Q P, and lambda_q=Q lambda. The exact action-major integer
residual for coordinate j is

\[
(R_{q72})_{aj}=\sum_k(G_{q48})_{jk}(w_q)_{ak}
+\lambda_q Q((w_q)_{aj}-(p_q)_{aj})-(H_{q48})_{aj}Q.
\]

Thus `R_q72=Q^3 R`, and the exact rational upper bound is
`sum(R_q72^2)/(Q^5 * lambda_q)`. Integer accumulation includes the final
quantized coefficients, so it captures both solution and coefficient-rounding
error. The native bounds allow at most 65 terms, each Gram/RHS magnitude at
most 2^70, coefficients/prior magnitudes at most 2^27, and lambda_q at most
2^40. The full signed residual magnitude is below 2^105 and fits i128. Squaring
it in i128 is unnecessary and could overflow; the implementation instead
forms an outward-rounded floating upper bound from the exact integer residual.

In the inspected implementation, integer-to-f64 magnitude conversion is rounded
up with `next_up`, division by Q^3 is an exact normal binary scaling, and the
square, sum, and final division by lambda are each bounded upward. Lambda's
Q24 decoding is exact within the declared range. These operations stay in the
normal finite f64 range under the above bounds. `verify_algebra.py` independently
checks the residual scale and gap identity using exact rational arithmetic on
a two-coordinate fixture.

This is a bound on the stated empirical quadratic objective for decoded Q24
inputs/targets. It does not imply heldout improvement, small runtime action
error, or valid output ranges. The unregularized-bias objective discussed above
does **not** satisfy A>=lambda I; for that objective the analogous bound needs
a valid lower bound on the smallest eigenvalue of A. The HIA `QRR1` candidate
checks a coordinate residual's arithmetic. Agreement with a reported residual
does not establish that the residual is small or the model useful.

### Preservation capacity and quantization

Let columns of K be protected fixed representations and let P=I-K K-dagger
be their orthogonal null-space projector. Any edit Delta W=ZP satisfies
Delta W K=0. For new keys X and desired residual outputs D, such an edit exists
exactly when `ker(PX)` is a subset of `ker(D)`, equivalently
`D = D (PX)-dagger (PX)`. In that case `Delta W = D (PX)-dagger` is a
minimum-norm solution. This follows from the consistency condition for a linear
matrix equation. If K has full row rank, P=0 and only D=0 is feasible.
Finite-dimensional exact preservation therefore consumes editable capacity;
adding Cells or new features may be necessary. This statement concerns fixed
representations, not preservation of every nonlinear language-model behavior.

For coefficients rounded to the nearest Q24 value without clipping, each
coefficient error is at most 1/(2Q). On features |x_j|<=8, a decoded action score
differs from its real-valued affine score by at most `(8d+1)/(2Q)+1/Q`,
including the runtime's final truncation. If the best two real scores have a
margin above twice that bound, quantization preserves their order. This bound
does not apply when weights or outputs exceed runtime bounds. Value,
uncertainty, and abstention require their own qualified targets and checks.

## 4. Proposition 2: when teacher specialization can improve a router

Suppose all Cells expose the same externally meaningful action space. Let
q_i(a|x) be Cell i's action distribution and
`r_i(x)=E[ell(A,Y)|X=x,A~q_i]`, where the task loss ell is in [0,1].
The oracle i*(x) minimizes r_i(x); it does not observe the test answer Y.
Assume a router has estimates with
`max_i |rhat_i(x)-r_i(x)| <= epsilon` on the relevant contexts.

**Claim.** Selecting the smallest estimated risk yields

\[
r_{\hat i(x)}(x)\le\min_i r_i(x)+2\epsilon. \tag{3}
\]

If selection is restricted to a shortlist C(x), add its oracle gap
`g(x)=min_{i in C(x)} r_i(x)-min_i r_i(x)` to the right-hand side.
If a student p distills the routed distribution q with
`E_X KL(q(.|X)||p(.|X)) <= kappa`, its one-step task risk is at most

\[
E_X\min_i r_i(X)+2\epsilon+E_X g(X)+\sqrt{\kappa/2}. \tag{4}
\]

**Proof.** Insert rhat at the chosen and best indices:
`r_chosen <= rhat_chosen+epsilon <= rhat_best+epsilon <= r_best+2epsilon`.
The same argument on C yields g. The difference in expectations of a [0,1]
loss is bounded by total variation; Pinsker and Jensen bound its mean by
`sqrt(E KL/2)`. This proves (4) for a fixed evaluation input distribution.
It is not a bound on a student's closed-loop occupancy after many actions.

Two teachers can consequently outperform either alone when their domain risks
are complementary and the router's gap is small. A uniform mixture only has
the log-loss bound
`-log(sum_i alpha_i q_i(y|x)) <= sum_i alpha_i[-log q_i(y|x)]`;
it need not beat the best teacher. An oracle-gated upper bound must be reported
separately from the learned router, never used as its measured performance.

For black-box teachers with different tokenizers, score or distill complete
observable responses or a common action schema. Token probability vectors and
unrelated internal features cannot be averaged just because their shapes
match. FedDF is evidence that functional distillation can combine heterogeneous
models in its tested settings [R2]; it is not a theorem about arbitrary agents.
Continual model routing itself needs learning and retention as the model hub
grows [R3]. More registered models increase selection and validation work too.

## 5. Proposition 3: a sufficient stability condition for recurrent circuits

For a recurrent circuit, consider the declared update
`h_i^{k+1}=g_i(b_i(x)+sum_j A_ij h_j^k)`. Assume each g_i is L_i-Lipschitz,
the state domain is complete and invariant, and positive weights v_i satisfy

\[
q=\max_i\sum_j L_i\|A_{ij}\|\,v_j/v_i<1. \tag{5}
\]

**Claim.** The synchronous map has a unique fixed point, with iteration error
at most `q^k ||h^0-h*||_v`, where `||h||_v=max_i ||h_i||/v_i`.
If each computed update has bounded error at most eta in that norm, then

\[
\|\tilde h^k-h^*\|_v\le q^k\|\tilde h^0-h^*\|_v+
\eta(1-q^k)/(1-q). \tag{6}
\]

**Proof.** Lipschitz continuity and the triangle inequality give
`||F(h)-F(h')||_v <= q ||h-h'||_v`. The contraction theorem gives the
fixed point. The inexact recursion satisfies `e_{k+1}<=q e_k+eta`;
summing its geometric series gives (6). Stale messages may be included in eta
only when their induced error is bounded. Arbitrary dropout, unbounded delay,
or unconstrained model replacement is outside this statement.

This is a sufficient execution-stability condition, not a theorem that a
useful topology or biological organization emerges. A practical first circuit
can be a bounded-depth DAG with sparse top-k routing. Recurrent connections
need explicit stability budgets and typed, versioned representations.
Evaluate a proposed edge on complete-task gain, including interactions with
existing edges; correlated co-activation alone does not establish usefulness.

### Communication and delayed gain

For a sequential remote path, a basic measured latency model is
`L_path = sum_e (message_latency_e + payload_bytes_e / throughput_e) + compute`.
Use the actual message protocol rather than assuming all links cost one RTT.
Pipelining changes throughput but does not erase the critical path. Co-locate
frequently communicating Cells, batch messages, reuse frozen features, and send
bounded latent packets or adapter/statistics updates across slow links.
An ordinary full scan router costs O(N); a hierarchical or approximate index
trades search cost against the shortlist gap g in (4).

For utility `U=score-lambda_L*latency-lambda_B*bytes-lambda_C*compute`, accept a
new edge only when a lower bound on its score gain exceeds an upper bound on
its added cost (and its retention constraints pass). Under nonnegative added
cost Delta C and discounted gain gamma^d Delta R after d delays, the condition
is `gamma^d Delta R > Delta C`; for 0<gamma<1 and 0<Delta C<Delta R this
requires `d < log(Delta C/Delta R)/log(gamma)`. It explains why an accurate
remote specialist can still lower total utility.

HIA can express fixed-width arithmetic, kernel fusion, bounded buffers,
versioned interfaces, and deterministic head evaluation. Those are useful
implementation opportunities. It cannot remove communication latency,
identify absent data, establish representation alignment from types alone,
or turn (1) into a solver for arbitrary nonlinear representation learning.

## 6. Proposition 4: an anytime gate for measured useful updates

At trial t, freeze the candidate and incumbent before evaluation. A group is an
independent sampled episode/session cluster, not a token. If multiple examples
share a task template, user, source, or trajectory, sample and aggregate at the
dependence unit justified by the sampling process. A split label alone does not
prove independence. Let both models receive the same group and let their
bounded scores differ by D_tg in [-1,1].

Assume, conditional on all history before trial t, that the n_t evaluation
groups are independent draws from the declared evaluation distribution D_t,
and the frozen candidate has not seen those groups or their labels. The
candidate may depend on every previous trial. Define its conditional expected
gain mu_t and choose positive risk budgets alpha_t with sum_t alpha_t<=delta.

\[
\mathrm{LCB}_t=\bar D_t-
\sqrt{2\log(1/\alpha_t)/n_t}. \tag{7}
\]

**Claim.** Accepting only when `LCB_t>0` makes the probability of ever accepting
a candidate with mu_t<=0 at most delta, even with adaptive candidates and an
adaptive stopping time.

**Proof.** Conditional Hoeffding for independent variables in [-1,1] gives
`P(bar D_t-mu_t >= b_t | history) <= exp(-n_t*b_t^2/2)=alpha_t`.
If mu_t<=0 and LCB_t>0, this event occurred. Taking expectations and applying
a union bound over the countable trial sequence gives at most
`sum_t alpha_t<=delta`. Independence between different trials is unnecessary;
the conditional fresh-group assumption at each trial is necessary here.

Use `alpha_t=delta/[t(t+1)]`, whose sum telescopes. For K predeclared
capability/retention comparisons, allocate each `delta/[t(t+1)K]` and apply
the same bound to its signed slack. A noninferiority slack may have nonzero
allowed degradation, which must be declared before testing. This is the
allocation used by the companion Chain research gate. The alternative
`6delta/(pi^2 t^2)` is valid but unnecessary for this implementation.
The bound covers one frozen study, including its fixed parent and controls.
Changing the parent or starting a new plan needs a study-level allocation;
resetting each plan to the same delta does not preserve a lifetime delta.
For example, allocate study s the budget `delta_s=delta/[s(s+1)]`, then
comparison (s,t,k) receives `delta/[s(s+1)t(t+1)K_s]`. Summing over all three
indices is at most delta. The durable owner, not this algebra, must enforce
the study sequence and prevent budget resets.

The trial counter and spent budgets must persist across restarts, identities,
rejected proposals, and equivalent re-submissions. Every attempted use of
evaluation feedback counts. Repeatedly using an exposed fixed holdout does not
satisfy this proof. Neither does treating correlated turns as independent
examples. At n=100, even alpha=0.05 gives a Hoeffding radius about 0.245;
small claimed gains require many independent groups or a separately justified
tighter sequential method. This conservative bound is not a power guarantee.

The gate's claim is about D_t, under its assumptions. It does not prove useful
behavior on every future distribution or authenticate evaluator honesty.
Model hashes bind artifacts, while challenge selection, source independence,
measured scores, and incentive allocation need their own evidence.
The chain should settle a measured improvement and its lineage; it need not
make every training operation a consensus operation. Replaying a computation
does not by itself show a useful model improvement or a unique historical
training cost. Functional contribution and claimed compute expenditure are
different quantities.

## 7. Experiments that can resolve the remaining claims

| Question | Required comparison | Primary measurement |
|---|---|---|
| Are merges and RLS algebraically correct? | Q48 exact pooled moments; explicit action permutation; batch ridge; RLS; sample-order changes | Exact integer equality and floating residuals |
| Is local analytic learning faster? | Same frozen features/targets and prior; RLS/Cholesky versus shuffled minibatch SGD/Adam with tuned rates | Time and memory to the same heldout quality, including encoding and setup |
| Do heterogeneous teachers help? | Each teacher, uniform mixture, learned router, compatible pooled learner, centralized distillation, separately labelled oracle | Per-domain task return, router gap, calibration, negative transfer |
| Do more users/Cells help? | Fixed total data/compute and separately fixed data per client; 4/8/16/32 Cells; non-IID partitions; duplicate controls | Quality versus effective new data, compute, bytes, and p50/p95 latency |
| Does a circuit improve complete tasks? | No edge, random sparse edge, learned sparse edge, dense graph; measured delays and churn | Paired task gain minus full cost, old-task retention, task-level failures |
| Does an editor replace BP at scale? | Strong local FT with replay, edit methods, frozen-head analytic solve, and encoder-adaptation control | Edit success plus unrelated capabilities, total time/VRAM, long-horizon retention |
| Is the useful-update gate calibrated? | Fresh independent grouped challenges, precommitted candidates, persistent trial accounting | False acceptance and power across repeated null and positive simulations |

Use predeclared train/development/final splits by source and episode, with
unseen task families where appropriate. Hyperparameters and routing decisions
use development data only. A final challenge is used once. Report paired
differences across at least 20 independent seeds for the small synthetic
mechanism experiment, and report all domains and failed conditions. Vary
teacher noise, redundant data, incompatible schemas, and insufficient feature
capacity as explicit scientific controls. No user trace or third-party account
is needed for these synthetic checks. Public trajectory corpora such as
AgentTuning and AgentBank give subsequent research baselines, subject to their
actual data licenses and split conventions [R10, R11].

The algebra check in this directory is intentionally smaller in scope than
these learning experiments. Run from the repository root:

```sh
python experiments/trace_useful_learning_v1/verify_algebra.py --output experiments/trace_useful_learning_v1/algebra_results.json
```

It checks exact Q48 shard/permutation identities, one-global-prior ridge,
weighted RLS, preservation projections, the mean-weights counterexample, and
the arithmetic of an alpha-spending schedule. Its JSON records NumPy/Python
versions and the script hash. It neither connects to external services nor
reads real trajectories. See [REFERENCES.md](REFERENCES.md) for the distinction
between closed-form edits and fully backpropagation-free learning.

The retained [32-seed check](algebra_results.json) passed: exact integer moment
and action-permutation identities held; the largest weighted-RLS/batch mismatch
was 1.28e-15 and the largest protected-key residual was 3.77e-14. The separate
rational fixture verified the Q72 scale and objective-gap equality exactly.
These are algebra verification results, not improvements in model quality.
