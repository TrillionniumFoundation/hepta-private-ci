# Decentralized Cell learning and useful circuits

Research date: 2026-12-28, America/New_York. This analysis addresses the requested
multi-teacher trajectory-learning system against existing Hepta interfaces.
Executed measurements and pinned implementation evidence are in README.md.

## 1. Observable trajectories and the learned object

An authorized host adapter records available observation, proposed action,
actual tool request, returned result or error, causal predecessor, visible task
outcome and resource cost. Bind provider/model/tool/schema/protocol versions,
source scope, event identity, encoder and generation. Teacher behavior is an
imitation target; independently observed task outcome supplies a different
quality signal. Preserve failures and teacher disagreement.

Black-box behavior does not expose the teacher's weights, hidden activations,
private reasoning or entire environment. Distill multiple teachers into one
observable semantic space. Do not average tensors from unrelated model
architectures or assume that equal feature widths imply equal meanings.

MCP supplies tool communication, not the complete training protocol. Its
[2026-07-28 overview](https://modelcontextprotocol.io/specification/2026-07-28/basic)
deprecates sampling, roots and logging. Version the adapter against the protocol
actually used. The [tools specification](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
also separates completed calls from unknown outcomes: a missing response need
not mean an external action did not occur. Training replay uses saved outcomes
or resettable environments, not repeated real-world side effects.

The architecture has local observation/consent, shared encoding and typed Cell
state, local candidate learning, sparse circuit execution, independent task
evaluation, and Chain publication/accounting. Sensitive raw traces stay with
their authorized owner. Statistics, gradients and parameter updates can also
reveal information; aggregation alone provides no privacy guarantee.

## 2. Fixed-feature distributed learning

The existing HeadStatisticsV1 already defines Q24 features and targets, unit
row weights, an appended bias, action-major RHS, sample exclusion and semantic
version pins. Let z in R^p include that bias, y in R^a, shared prior W0 and
lambda > 0. The bias is explicitly regularized:

    F(W) = sum_i ||W z_i - y_i||^2 + lambda ||W-W0||_F^2
    S = lambda I + sum_i z_i z_i^T
    T = lambda W0 + sum_i y_i z_i^T.

**Partition equivalence.** If all rows have the same encoder, feature schema,
normalization, target units, objective, prior, generation and action meanings,
and partitions are disjoint, merging unregularized moments and adding the prior
once gives exactly the centralized minimizer in exact arithmetic.

Proof: v^T S v >= lambda ||v||^2, so S is positive definite. The normal equations
are W S=T and have one solution. Disjoint summation produces identical S and T.
Use factorization and triangular solves rather than an explicit inverse.

This does not require identically distributed worker data. It does require
identical variable meanings. Explicit action permutation can preserve meaning;
an encoder change cannot be treated as that permutation. For an invertible
coordinate change z'=A z, known A can transport the equivalent parameterization,
but an isotropic prior generally becomes anisotropic. A noninvertible map can
discard information and does not preserve that full equivalence.

Individual fitted weights cannot generally be averaged. Use one feature plus
bias, z1=(1,1), y1=1, z2=(3,1), y2=0, lambda=1 and W0=(0,0). Worker solutions
are (1/3,1/3) and (0,0), giving average (1/6,1/6). Adding unregularized moments
and one prior instead gives (-1/17,7/17). Duplicating the prior gives (0,1/4).
These exact rational examples satisfy the same regularized-bias convention as
the implementation. The numerical study also records a separately labelled
unaugmented scalar illustration (1/4 versus 1/11), not a CellHead fixture.

The equivalent recursive least-squares update for a new row is

    k = P z / (1 + z^T P z)
    W_new = W + (y-W z) k^T
    P_new = P - k z^T P,

with P initially I/lambda and W initially W0. Substituting the rank-one
inverse identity into the normal equations proves the recurrence. This avoids
backpropagation through the encoder for a local supervised quadratic fit.
It does not remove the need to learn good representations or reliable targets.

## 3. Numerical and quantization bounds

For exact moments S,T and candidate Wt, put R=Wt S-T. Then
||Wt-W*||_F <= ||R||_F/lambda. Moreover

    F(Wt)-F(W*) = tr(R S^-1 R^T) <= ||R||_F^2/lambda.

The identity follows by expanding the quadratic about its stationary point.
The bound follows from S >= lambda I. These bounds can use the Rust solver's
exact integer normal-equation residual for the quantized candidate. A small
floating diagnostic alone does not account for rounded moment conversion.
With Shat=S+Es, That=T+Et, the error bound additionally contains
(||Et||_F + ||Wt||_F ||Es||_2)/lambda.

Nearest Q24 coefficient rounding without clipping is at most 1/(2*2^24) per
coordinate. For exact affine evaluation, an output's error is at most
||z||_1/(2*2^24). An argmax gap greater than twice the full per-output error
preserves the selected action. Actual inference rounding/saturation must be
included separately; a weight-only bound does not cover those operations.

The new Rust component only produces an identity-bound candidate. Deployment
still needs independent evaluation, current owner/version checks, state
compatibility, durable journals and actual cold next-use. Finite-value,
factorization, residual, quantization-range and explicit edit-radius failures
must reject the candidate without changing the original head.

## 4. What current editing research supports

[EMMET](https://aclanthology.org/2024.findings-emnlp.903/) unifies equality and
least-squares preservation/insertion objectives. The closed-form final write
does not imply that finding a desired hidden value used no optimizer.
[AlphaEdit](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)
protects a specified subspace. Relevant formal 2026 work includes
[StableEdit](https://proceedings.mlr.press/v306/ma26f.html),
[sequential-regularization analysis](https://proceedings.mlr.press/v306/wang26ki.html)
and [RLSEdit](https://ijcai.org/proceedings/2026/265). Cumulative statistics,
anchors, normalization and preservation tests are useful design ingredients.

**Finite hard-protection capacity.** If Delta W K0=0 and rank(K0)=p, then
Delta W=0. In general each editable row lies in a space of dimension at most
p-rank(K0). A nonzero target residual in an unavailable direction is incompatible
with those hard constraints. This null-space fact does not rule out soft
preservation, side memory, more Cells, or representation changes.

HCSN thresholds, first passage and resets can change event sequences after a
parameter edit. An affine fixed-feature proof does not cover the entire
nonlinear recurrent system. [TTT](https://proceedings.mlr.press/v267/sun25h.html)
learns hidden state at test time, which is distinct from outer representation
training. General semantic learning, exploration, deep credit, multimodal
generation, retention and scale still require their own demonstrated mechanism.

## 5. Efficient circuits and functional organization

A Cell exposes typed ports, bounded private state, model/version identity,
resource envelope, locality, availability and uncertainty. Keep the seven
functional families PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN and communication as a
cross-cutting contract. Share immutable compatible encoders; one logical Cell
does not require a complete model replica or operating-system process.

Optimize expected task loss plus declared routing, activation, communication,
failure and recovery costs. Compare learned routing with strong single systems,
fixed sparse routing, random sparse routing and dense combinations. Dense may
improve accuracy at higher cost; fix cost weights before the final comparison.

At most k outgoing edges per Cell bounds stored edges by O(Nk). It does not
make selection O(k): scoring every Cell remains O(N), while considering every
new pair is O(N^2). Typed retrieval, locality and hierarchical routing can bound
candidate search, subject to measured quality loss. Batch small messages and
avoid wide-area round trips for individual scalars or tokens. Staleness,
replicas, backpressure and unavailable experts need explicit behavior.
[Factored Gossip DiLoCo](https://proceedings.mlr.press/v306/hewa-koneputugodage26a.html)
supports studying synchronization/goodput tradeoffs, not automatic useful-work
verification or BP-free training.

Call an edge functional when removal, message randomization or replacement with
a resource-matched alternative changes fresh-task performance. Correlation is
insufficient. For independent uniform bits and an XOR target, either bit alone
has optimal squared loss 1/4, while both determine the target. Each initial
singleton marginal gain is zero, but the pair's gain is 1/4. Singleton-greedy
growth can miss such complementary motifs. Joint proposals need an explicit
search budget and fresh evaluation.

For fixed input, ||F(s)-F(t)|| <= L||s-t|| with L<1 is a sufficient contraction
condition for a recurrent circuit. Stable individual Cells do not imply stable
feedback coupling. Reset maps, delays and scheduling need separate bounds or
finite execution budgets.

## 6. Why more users need not imply more intelligence

Independent relevant observations can add information. With fixed total weight,
uniformly repeated rows produce the same moments; deduplicating the same event
IDs produces no additional moments at all. Unnormalized repetition can merely
weaken the regularizer. Replicating Cell registrations does not create a skill.

Measure distinct task/source clusters, coverage, teacher disagreement, retention,
verified useful updates per hour and evaluation cost. Admissible data, learner
capacity, network, independent evaluation and actual adoption each bound useful
throughput. More workers past the bottleneck increase queues.

Complementary specialists and a competent router can outperform each individual
teacher on a task mixture. They still need to beat a complete teacher-selector
baseline on cost or quality. Passive imitation also changes distribution after
deployment. [DAgger](https://proceedings.mlr.press/v15/ross11a.html) motivates
corrective labels on learner-induced states in an authorized environment;
passively copying successful teacher traces does not inherit its guarantee.

## 7. Chain accounting and useful-work evidence

Execution, artifact identity, predictive efficacy and consensus agreement are
different statements. Keep raw training and frequent inference off chain.
Use Chain interfaces for identities, publication, evaluation references,
accounting and accepted release metadata. A submitter's training score must
not automatically confer voting power or money.

For frozen candidate j and complete control k on prospective cluster n, let
d_nk=loss_control-loss_candidate-rho*(cost_candidate-cost_control). Costs include
the declared collection, teacher query, fitting, validation, routing, network,
inference, failure and recovery work, with explicit amortization. Commit bounded
loss/cost rules and grouping before outcomes; retain all failures.

The Chain increment evaluates every preregistered control in one atomic ledger.
If at least one fixed comparator has E[d_nk | past] <= delta for every cluster,
its predictable nonnegative betting process is a null supermartingale. Joint
crossing of all comparator processes at 1/alpha_j is contained in crossing of
that null process, so its probability is <= alpha_j. Comparator dependence is
allowed; the minimum statistic need not itself be a supermartingale. Allocate
candidate risk once, e.g. alpha_j=alpha_total/(j*(j+1)), across all attempts and
ledger copies. User names do not establish independent clusters.

This is conditional statistical evidence. Source authentication, independent
task exposure, physical cost measurement, external ownership resistant to
rollback, ordinary installation and payment still have to be provided by their
actual owners. The accounting component does not establish those facts itself.

## 8. HIA's role

HIA can support shared-feature dispatch, bounded state transitions, fixed-point
arithmetic, batched heads, numerical kernels and durable candidate installation.
Explicit machine plans specify layout, precision, registers, ABI and batching.
Compare Rust and HIA on the same inputs, numerical contract and complete work.

Reference checks should cover integer moments, solve, quantization, serialized
candidate and actual next-use. Existing native HIA event-kernel tests are distinct
from this Rust solver. This increment does not count Rust/NumPy computation as
HIA execution or claim a native training speedup. Missing labels, bad features,
network latency and an absent consensus runtime require their own solutions.
