# Native two-Cell context state

The implementation is [context_filter.rs](../../codex-rs/hepta-neuron/src/context_filter.rs).
It evaluates two immutable native `CellHeadV1` instances through their ordinary
`evaluate` path. It introduces a bounded recurrent state into the numerical
Cell layer. Its current API consumes an explicitly supplied feature batch and
numeric feedback; the text/multimodal capture and permission owner remains an
integration requirement.

## Statistical model and update

Let the hidden context be S_t in {0,1}, with an equal initial prior and symmetric
switch probability q in [0,1/2]. Conditional on the visible feature x_t and S_t=s,
the numeric target has mean f_s(x_t) and independent Gaussian coordinates of
known common variance sigma squared. Both heads, feature meanings, target units,
noise and hazard stay fixed. This is a specified observation model, not a claim
that arbitrary agent trajectories have Gaussian errors.

Visible features are exogenous: conditional on the available history, observing
x_t supplies no additional evidence about S_t and does not change the specified
transition prior. If feature likelihoods differ between contexts, their log
likelihood ratio must also enter the posterior. Specifying only y_t given x_t
and S_t does not justify omitting that information.

Write z_t for posterior log odds of context 0 after t observations. Define

\[
 T_q(z)=\operatorname{logit}\{q+(1-2q)\operatorname{sigmoid}(z)\},
 \qquad
 L_t=\frac{\|y_t-f_1(x_t)\|^2-\|y_t-f_0(x_t)\|^2}{2\sigma^2}.
\]

The streaming update is z_t=T_q(z_{t-1})+L_t with z_0=0. Applying a transition
before the first observation leaves the equal prior unchanged. For a future
target after the last visible feedback, the correct predictive probability is
p_{t+1}=q+(1-2q)sigmoid(z_t). The returned conditional mean is
p_{t+1}f_0(x)+(1-p_{t+1})f_1(x). Omitting this final unobserved transition would
incorrectly transfer the certainty about the last context to the next one.

The likelihood expression follows by cancellation of the equal Gaussian
normalizers. Bayes' rule gives the additive log likelihood ratio; summing over
the two possible preceding states gives T_q. Induction therefore makes the
scalar update equal to the full hidden-path posterior under these assumptions.

## Stability and numerical interpretation

For 0<q<=1/2, let a=1-2q. The equivalent expression
T_q(z)=2 atanh(a tanh(z/2)) gives

\[
 0\le T'_q(z)=a\frac{1-\tanh^2(z/2)}{1-a^2\tanh^2(z/2)}\le a.
\]

Thus two computations with equal likelihoods contract a previous log-odds
difference by at most 1-2q. If each full update incurs additive error at most
eta, then

\[
 |e_t|\le (1-2q)^t|e_0|+
 \eta\frac{1-(1-2q)^t}{2q}.
\]

This is a conditional numerical bound: the implementation does not currently
establish an eta bound for platform `exp`, `ln`, `ln_1p` and conversion to f64.
It must not be treated as bit-deterministic consensus arithmetic. When q=0,
T_0(z)=z, so the implementation retains log odds directly. Round-tripping through
a probability that has rounded to zero or one would lose evidence and obstruct
later cancellation. For q>0, the Q24 minimum positive hazard keeps the transition
prior away from the logarithm endpoints.

Native heads limit their action width to 16 and accepted action/target values to
[-8,8] in Q24. The squared-error difference is accumulated exactly in i128; Q24
scaling cancels against sigma squared before the f64 likelihood calculation.
Sigma is restricted to [1/4096,8]. The maximum lifetime is 1,000,000 observations.
These bounds limit arithmetic and work; they do not calibrate real observations.

## Ownership and version transitions

The profile digest includes both ordered head digests, the complete
`HeadLearningContractV1`, Q24 hazard, noise scale and lifetime cap. That contract
binds encoder, feature schema, normalization, target units, action ordering,
objective, prior and generation. The same batch must contain both Cell IDs with
the expected encoder, generation and feature width. Their common semantic
meaning is asserted by the supplying owner; it cannot be inferred from equal
vector dimensions.

The live state has no setter and no wire import. Editing either head or changing
the semantic profile requires a new instance, followed by an explicit reset or
authorized history replay. An old posterior is not generally sufficient to
reconstruct the posterior under changed likelihoods. The example and proof in
[THEORY.md](THEORY.md) show the information loss.

Observations use monotonically consecutive sequence numbers. The most recent
event is bound to its sequence, request, input, features, target and profile.
An exact retry returns the previous committed state without another head
evaluation. A changed retry, gap, invalid batch, out-of-range target, abstaining
head or exhausted capacity cannot partially update the state. Historical global
deduplication and current rights checks still belong to the source owner.
`predict_next` is read-only and the result carries `AuthorityPosture::DENY_ALL`.

The additional recurrent state is constant size, plus the two immutable heads
and one returned action vector. A new observation or prediction evaluates each
head once: O(p a) arithmetic for p features and a actions. This is a concrete
constant-memory two-Cell circuit. Unbounded discovery, independently administered
training and a complete foundation model require further components and evidence.

## Independent verification

The [native tests](../../codex-rs/hepta-neuron/src/context_filter_tests.rs) construct
real Cell heads and use a numeric identity encoder only as a test fixture. The
strongest numerical reference enumerates every hidden path for six observations
at q=0,1/8,1/2, computes its unnormalized density directly, then sums terminal
state probabilities. It uses neither the implementation's recurrence nor its
sigmoid helper. Other cases cover the unobserved next transition, saturated
probability cancellation when q=0, version reset, exact retry, ordering, bounded
capacity, mismatched generation, missing Cell membership and abstention.

Actual native test execution is reported in the shared native-learning evidence;
the existence of this document or these tests alone is not a passing result.
