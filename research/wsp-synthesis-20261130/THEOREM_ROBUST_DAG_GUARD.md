# Conditional robust NDU guard on a shared finite DAG

Status: mathematical derivation and source-informed peer review; no new model, graph,
transition estimate, dynamic-program evaluation or empirical qualification was executed.
The existing two-worst residual analysis is a motivation, not an empirical test of
the uncertainty set below. Its saved-word decomposition is retained in
[PR7766](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7766).

## 1. Scope and data contract

Fix a finite state list and a common topological order. For one fixed policy, write

$
V=r+PV.
$

Here P has nonnegative entries only toward later states. Row sums need not equal
one. Terminal rewards and continuation costs must be encoded with exactly the
declared task semantics. In particular, a fee inside a transition-weighted sum
cannot be silently moved outside it.

The nominal graph has rhat and Phat. Let v be any retained finite vector,
including the represented words returned by an ordered binary64 evaluator.
Do not assume that floating-point v solves its nominal Bellman equation exactly.

An uncertainty contract must establish, entry by entry, throughout one declared set:

$
|r-\widehat r|\leq e_r,\qquad
|P-\widehat P|\leq E,\qquad
0\leq P\leq\overline P.
$

The vectors and matrices er, E and Pbar are nonnegative. Pbar obeys the same
acyclic order and covers every allowed transition. Missing states, unknown
transition destinations, cycles outside that order and arbitrary deployment
shift are outside this theorem.

## 2. Include represented-value residuals

Compute or bound the residual using the retained words as exact inputs:

$
\eta=\widehat r+\widehat P v-v,\qquad
b=e_r+E|v|+|\eta|.
$

Define e by a single reverse-topological recurrence:

$
e=b+\overline P e.
$

Equivalently, if the graph has at most N states,

$
e=\sum_{k=0}^{N-1}\overline P^k b.
$

There is no contraction or stochastic-row assumption: nilpotence follows from
the common finite DAG. A verifier may use exact rational arithmetic or proved
outward bounds. Unqualified floating arithmetic cannot itself certify an upper
bound.

**Claim.** For every graph in the declared uncertainty set, |V-v| <= e entrywise.

**Proof.** Set x=V-v. Algebra gives

$
x=(r-\widehat r)+(P-\widehat P)v+\eta+Px.
$

Thus |x| <= b + P|x|. At the last state, no transition term remains, so
|x| <= b=e. Assume the bound for every later state. Nonnegativity and P<=Pbar
give |x_i| <= b_i + sum_j Pbar_ij e_j=e_i. Reverse induction proves the claim.

If v is an exact nominal value, eta is zero. If v consists of stored F64 values,
eta must be retained unless a separate exact equality proves it zero. This is
the same distinction that mattered when separating action effects from
rounding residuals in the two-worst diagnostic.

## 3. Candidate versus KEEP

Build the preceding bound for the candidate policy E and the unchanged policy K,
over the same declared set of physical models. The error bounds may differ.

At the fixed initial state s0, define the exact difference of the two stored
represented values, g=vE(s0)-vK(s0). Then

$
V_E(s_0)-V_K(s_0)\geq
g-e_E(s_0)-e_K(s_0).
$

A candidate with g >= eE(s0)+eK(s0) is non-inferior for every model in that set.
Strict inequality gives a positive lower bound. For a fixed, known nonnegative
initial distribution, apply the same weights to this inequality.

If an implementation instead uses a stored rounded subtraction d, it must also
cover |d-g|. Reading the original F64 words as Fractions and comparing their exact
difference avoids treating a rounded display as the comparison authority.

The two policy errors can be conservatively added even if their uncertainties
are correlated. This is a sufficient guard, not a minimum-error bound or a
globally optimal editing algorithm.

## 4. Preconditions that a weight editor must not skip

1. **Policy stability.** The theorem fixes each policy over the uncertainty set.
   If uncertain features change the head argmax, that condition fails. Either
   prove the selected actions remain the same, including lowest-index tie rules,
   or use a separate robust-control relaxation covering all possible actions.
   A nominal action list alone is insufficient.

2. **Reward and fee coverage.** If r includes minus sum(p*fee), its uncertainty
   bound must include probability uncertainty, fee uncertainty and their joint
   variation. A fee-only error bar would not cover the same Bellman problem.

3. **Uncertainty-set validity.** No bounds er/E were estimated in this derivation.
   If data later supply a confidence set, the coverage statement must hold jointly
   over every state/action and every candidate used by the guard. Reusing search
   data does not automatically supply a new independent confidence guarantee.

4. **State semantics.** A collapsed feature that loses first-hit history cannot
   be repaired by assigning an unjustified small transition error. The shared
   state/support premise must be established first.

5. **Transaction scope.** A mathematical acceptance certificate does not prove
   persistence, process recovery or rollback. Those remain separate byte and
   lifecycle qualifications in HeptaRuntime.

## 5. Relation to the present implementation

The proposed fresh5 PDI_GUARD and REACHED_A_GUARD select a whole policy from a
complete known nominal graph. They do not presently implement the uncertainty
bounds above. The theorem identifies the additional certificate required to
extend a nominal no-regression statement to a specified model-uncertainty set.

This extension is unimplemented and untested. It does not establish prospective
trading returns, generalization of a fixed neural head, automatic discovery of
the true state, or permission to replace a production checkpoint.

Peer review in this research session independently confirmed the DAG induction
and required: an explicit nominal F64 residual, complete acyclic support,
probability-fee coupling coverage, fixed actions, and exact or outward final
comparison. No scientific execution was added for that review.
