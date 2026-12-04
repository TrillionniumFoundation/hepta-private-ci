# Feedback circuits and adaptive useful-work evaluation

Research supplement, 2026-12-04. This extends the fixed-DAG and fixed-feature
arguments in hepta-private-ci PR #7993 at
`34293b4f9abdc753d6e1ae058af8ad77cef8c0bd`. It does not repeat its ridge,
retention-nullspace, or feedforward cross-term results.

**Evidence boundary.** The results below are conditional mathematical arguments.
The accompanying standard-library script checks finite exact examples, not a
Hepta model, live user data, production transaction, or economic consensus.
There is no training run or claim that these gates already exist in the product.

## 1. Recurrent Cell composition needs a feedback condition

Consider a fixed recurrent computation with old states h_t and edited states
h'_t. Both receive the same external inputs and exogenous randomness. In a
specified invariant domain, suppose the actual new transition functions obey

\[
\|F'_i(z)-F_i(z)\|\le\delta_i,\qquad
\|F'_i(z)-F'_i(\bar z)\|
\le\sum_j L_{ij}\|z_j-\bar z_j\|,\quad L_{ij}\ge0.
\]

These assumptions must cover both executions, all consumed adapters, numeric
operations and state phases. A maximum on a finite set of observed trajectories
does not establish this domain-wide bound. With e_{t,i}=||h'_{t,i}-h_{t,i}||,
adding and subtracting F'_i(h_t) gives

\[
e_{t+1}\le L e_t+\delta,
\qquad e_t\le L^t e_0+\sum_{r=0}^{t-1}L^r\delta.
\]

The finite-horizon inequality needs no stability assumption. For a finite matrix
with spectral radius rho(L)<1, L^t tends to zero and the Neumann series converges,
so limsup e_t <= (I-L)^(-1) delta componentwise. Unlike a fixed DAG, L is not
nilpotent. A local perturbation can keep circulating and need not remain small.

A convenient sufficient witness is w>0, q<1 with Lw<=qw. For the weighted norm
||e||_w=max_i e_i/w_i and d=max_i delta_i/w_i,

\[
\|e_t\|_w\le q^t\|e_0\|_w+d(1-q^t)/(1-q).
\]

This condition also supplies an **invariant error bound** for asynchronous
updates that use old/new states under the same message schedule and delays.
If every initial history state obeys ||e||_w<=E and d<=(1-q)E, every component
update has error <=qE+d<=E; components that do not update preserve the bound.
This is induction on updates, not a convergence-rate theorem. It does not cover
different schedules, changed message identities, indefinitely stuck workers,
or a route whose branch changed. For those cases the scheduling or routing
error must be explicitly bounded or the relevant state included in the model.

At a logit output with fixed action coordinates and mask, an infinity-norm bound
eta preserves a unique old action only when the old gap exceeds 2 eta. The same
condition must hold at intermediate discontinuous route gates if the proof
requires the route to remain fixed. A reset threshold, a changed active versus
refractory population, and a timeout are not automatically Lipschitz operations.

### An exact recurrent failure that individual edit checks miss

Take the two-Cell linear recurrence h_{t+1}=A h_t with

\[
A_0=\begin{bmatrix}0&2\\2/5&0\end{bmatrix}.
\]

Its square is (4/5)I. Edit one edge from 2 to 12/5, or independently edit the
other from 2/5 to 12/25. Each separately edited matrix has square (24/25)I,
and hence is asymptotically stable. Together the square is (144/125)I: positive
states grow by 144/125 every two steps. The two changed coordinates are disjoint.
Each candidate's stability check against the old partner is insufficient for
their joint adoption. The new issue beyond the feedforward example is loss of
feedback stability, not merely a one-step output cross term.

From initial state (1,1), after 40 transitions both coordinates equal about
0.0115292 for the baseline, 0.4420024 for either separate edit, and 16.9453125 for
the joint edit. The script obtains these from exact rational matrix iteration;
these are constructed recurrence magnitudes, not measured Hepta activations.

This motivates a local strongly connected component as a useful unit of joint
validation and version binding. It does not require all Cells to share a global
lock, and it does not prove present Circuit V2 implements a recurrent neural net.

## 2. A score-only holdout can become training information

Suppose a validation interface reports the exact number of correct predictions
on n distinct known inputs with unknown binary labels y_1,...,y_n, and permits
the analyst to choose a separate prediction for each input. An all-zero query
returns c_0. A query that changes only prediction j to one returns c_j. Then

\[
c_j-c_0=2y_j-1,\qquad y_j=(c_j-c_0+1)/2.
\]

Thus n+1 aggregate queries recover every label. A subsequent lookup candidate
scores perfectly without any information about labels on previously unseen
inputs. The script verifies recovery for all 256 possible label vectors when
n=8. This is a constructed interface-level example, not evidence that any
particular repository endpoint permits the necessary per-input predictions.

Returning only an aggregate count therefore does not by itself make repeated
adaptive evaluations independent. A bound containing log(M/alpha), with M the
number of adaptively generated candidates, is generally invalid if every
candidate is selected using the same holdout feedback. A union bound over a
precommitted finite hypothesis class is valid under its sampling assumptions;
the number of adaptive calls is not that class size. Hashing or signing the
scores does not remove this statistical dependence.

In Hepta terms, a development feedback partition may guide the editor. A final
adoption audit must use a candidate frozen before an independently generated
evaluation block, or a formally specified reusable-holdout mechanism with its
own privacy/information accounting. Repeated screenshots, teacher copies and
derived trajectories from one event must not be counted as independent users.

## 3. A simple sequential rule valid across continued attempts

Here is a deliberately conservative sufficient rule, not a claim of an optimal
test. At attempt k>=1, condition on all previous information. Freeze the complete
candidate, parent, runtime, task distribution, score, clipping, pairing and audit
policy. Draw a fresh block of conditionally independent tasks from its declared
distribution Q_k. Let D_{k,i} be the candidate-minus-parent paired score, bounded
in [-1,1], with conditional mean mu_k. The candidate must not change during this
block. Correlated events should be combined into an independent cluster score
or treated under another justified dependence model.

For a sample count n_k fixed before seeing this block, let
alpha_k=alpha/[k(k+1)] and

\[
L_k=\bar D_k-\sqrt{2\log(1/\alpha_k)/n_k}.
\]

Hoeffding's inequality for a variable with range two gives, conditionally on the
past, P(mu_k<L_k)<=alpha_k. Taking expectations and summing over attempts yields

\[
P(\exists k: \mu_k<L_k)\le\sum_{k\ge1}\alpha/[k(k+1)]=\alpha.
\]

An acceptance rule L_k>epsilon therefore controls false claims of improvement
over epsilon simultaneously across this sequence, given the assumptions. This
does not prove future distribution stability, reward validity, or honest task
sampling. An online stopping rule within a block cannot reuse this fixed-n
formula unmodified. One elementary anytime alternative replaces alpha_k by
alpha_{k,n}=alpha/[k(k+1)n(n+1)] before applying the same bound; summing both
telescoping series gives simultaneous validity. It is often very conservative.

**Complete reuse boundary.** The error budget belongs to the complete declared
claim family: all workers, users, branches, retries, editor programs, metrics and
model generations included in a joint success statement. It cannot be reset by
renaming a candidate, changing its parent or opening another submission account.
For predeclared subfamilies f, choose alpha_f with sum_f alpha_f<=alpha and spend
alpha_f/[k(k+1)] within each. An append-only evaluator can allocate unique attempt
indices and bind candidate/parent/runtime/task hashes before sampling; the
cryptographic binding enforces ordering, while data isolation supplies the
statistical premise. Neither implies the other. Multiple secondary claims need
their own allocation or a justified simultaneous test.

A previously exposed block may later become development data, but is then no
longer an independent final audit of descendants influenced by that feedback.
Replaying an identical candidate/result is not a new independent observation.
An unchanged result may be reused as the same evidence with the same scope; it
must not be added again to a sample count. A proof or successful edit on one
model family also does not authorize another feature law, task population,
runtime, retention contract or hidden-coordinate mapping. Reusable WeightCode
programs recompute network-specific edits; that alone is not a transport theorem
for every downstream guarantee.

### An optional-stopping alternative

For a fixed candidate and desired improvement epsilon in [0,1], put
Z_i=(D_i-epsilon)/(1+epsilon), so Z_i is in [-1,1]. Under the conditional null
E[D_i | past]<=epsilon, and for a predictable stake lambda_i in [0,1],

\[
E_0=1,\qquad E_n=\prod_{i=1}^n(1+\lambda_i Z_i)
\]

is a nonnegative supermartingale: each new factor has conditional mean at most
one. The maximal inequality gives P(sup_n E_n>=1/alpha_k)<=alpha_k. Fixed mixtures
of such processes are also valid. This permits stopping for sufficient evidence,
futility or exhausted compute without paying for a preassigned duration.
It is a test of the specified conditional null; a population-mean interpretation
requires the stated task-sampling model. It does not license reusing an exposed
holdout or changing the candidate after observing its block.

The exact fixture enumerates all null fair-coin paths up to 20 observations for
epsilon=0, lambda=1/2 and alpha=1/20, including all earlier boundary crossings.
It verifies that the crossing probability is no greater than alpha. This finite
enumeration checks one example; the supermartingale argument supplies the stated
general guarantee. Power and the choice of a useful score are separate issues.

Reward accounting should separate this statistically qualified utility from
execution integrity, provenance, deduplication, availability and resource work.
No concentration inequality supplies a Sybil-resistant identity or an economic
cost lower bound. Reuse of a successful edit should save computation; paying its
nominal BP cost on every copy would defeat that goal.

## 4. When more trajectories can and cannot add information

Passive logging with no action coverage cannot identify unobserved outcomes.
Two environments may give identical observations and reward for every action
the teachers ever choose, yet assign opposite rewards to an unseen alternative.
All passive logged data then have the same distribution in both worlds, even
with arbitrarily many users. The best alternative actions differ. Resolving
this ambiguity requires authorized exploration, a trusted structural law or
other data that actually cover the alternative, not more copies of the same
trajectory.

For a finite label Y, receiver context X and a message M, ideal unrestricted
log-loss prediction has Bayes risks H(Y|X) and H(Y|X,M). Their difference is
exactly I(Y;M|X). This establishes an information-level reason to prioritize
private evidence. It does not claim positive information is sufficient for a
finite trained receiver to use it. A redundant message with zero conditional
information may still help a computationally limited receiver by doing work it
cannot perform itself; that is a different mechanism and needs matched-compute
controls.

Relevant controls consequently distinguish: no message; same-size shuffled
messages within relevant task strata; actual messages; and a text or typed-event
message from the same sender. Arbitrary cross-task shuffling may create an
out-of-distribution nuisance, so a failure after shuffling alone is insufficient.
Use fresh tasks from a different user or source, preserve old tasks, and account
for sender computation, serialization, transport, receiver work and validation.

### Same pooled objective versus per-user utility

An exact pooled optimum can harm an individual user even with correct source
binding and a positive ridge prior. Let every input have the same scalar feature
z=1, with two one-hot action targets. Source A contributes 100 targets (1,0),
source B contributes one target (0,1), parent w_0=(0,0), and lambda=1. Then

\[
J(w)=100\|w-(1,0)\|^2+\|w-(0,1)\|^2+\|w\|^2,
\qquad w^*=(100/102,1/102).
\]

The pooled objective improves from 101 to 301/102 (about 2.951). Source B's
prediction loss nevertheless rises from 1 to 20201/10404 (about 1.942). The exact
script checks stationarity, both objective values and this regression. This is
an ideal real-arithmetic action-readout example, not a Q24 model experiment.
More repeated majority trajectories can strengthen the harmful choice under
this specified objective. Equal-user weighting changes the objective and must
be declared explicitly; pooling equivalence cannot substitute for target-user
transfer and old-user retention checks.

## Primary-source context

- [LatentCommBench](https://arxiv.org/abs/2612.03355), 2026-12-02: seven latent
  communication methods, text/single-model references, causal and cost analysis.
- [MoE with DiLoCo](https://arxiv.org/abs/2612.01273), 2026-12-01: small-model
  experiments show infrequent synchronization needs attention to shared/expert
  coupling; this is not a theorem for autonomous Cell emergence.
- [WeightCode](https://arxiv.org/abs/2611.25476), 2026-11-19: reusable construction
  programs and bounded edits, with independently held-out evaluation.
- [Blind editing diagnosis](https://arxiv.org/abs/2611.28781), 2026-11-21:
  structured deployment faults, script controls and fault-free negative controls.
- [WSP scope](https://arxiv.org/abs/2611.09382), 2026-11-06: uneven transfer;
  six of sixteen editing trajectories retain the original weights.
- [WeightLoop v2](https://arxiv.org/html/2611.07319v2), 2026-11-14: feedback-fitted
  edits reconstructed against an original model, validation and persistent reload.
- [Sparks](https://rikiyat.github.io/blog/weight-space-programming/), 2026-11-02:
  targeted gains and a reported negative Gemma capability-addition experiment.
- [REA](https://arxiv.org/abs/2610.42053), 2026-10-30: asynchronous policy routing
  and bounded recovery, a runtime analogue rather than a weight-editing algorithm.
- [TrustMOPD v4](https://arxiv.org/abs/2609.23697), 2026-11-18 revision: supervision
  weighting on student prefixes under its teacher/reference access assumptions.
- [ReOPD v3](https://arxiv.org/abs/2607.04763), 2026-07-26 revision: replayed
  teacher prefixes and teacher-reliability versus student-occupancy mismatch.
- [Adaptive holdout reuse](https://arxiv.org/abs/1506.02629), 2015: statistical
  validity under adaptive analysis requires additional assumptions/mechanisms.
- [Confidence sequences](https://arxiv.org/abs/1810.08240), Annals of Statistics
  2021: general time-uniform inference tools; the elementary constructions above
  are derived explicitly and are not an implementation of that paper.
- [Verde](https://arxiv.org/abs/2502.19405), 2025-02-26: execution verification
  under a stated honest-provider assumption, distinct from learning utility.
