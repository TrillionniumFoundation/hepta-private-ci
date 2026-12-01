# Conditional exact robust guard on a finite DAG

Status: source and public-control plan only. No compilation, control execution,
original input evaluation or model-uncertainty estimation has been performed for
this module. The original mathematical source is preserved as
ORIGINAL_THEOREM.md with its exact Git identity and SHA in PROTOCOL.json.

## 1. Object certified

The caller supplies one finite state set, its complete common topological order,
a root index and a declared joint set of possible physical models. Two policies,
candidate and KEEP, have fixed legal actions throughout that same set. For each
policy and each member of the set, its exact task value satisfies

    V = r + P V,              P_ij >= 0, P_ij = 0 for j <= i.

This is a finite weighted DAG, not necessarily a normalized Markov chain. We do
not divide by row sums or assume contraction. The independent inputs rhat and
Phat describe a nominal model. Error bounds must cover every member of the
declared joint set:

    |r-rhat| <= er,   |P-Phat| <= E,   0 <= P <= Pbar.

The complete support and common order also apply to Pbar. The implementation is
narrower than the abstract theorem: Phat is nonnegative and all three transition
arrays must be zero outside the declared union of edges. Unknown destinations,
a missing state, a backward edge or a possible policy change are not admitted.

These are conditional premises. The program checks dimensions, signs, declared
actions and representable interval consistency. It does not estimate er/E/Pbar,
prove the declarations true or identify the real data-generating model. A common
model_set_id is a caller commitment, not authentication of empirical coverage.
The output therefore always says external_model_premises_verified=false and
production_authorization=false, including on a positive mathematical result.

## 2. Exact saved-value residual and bound

The vector v need not solve its nominal equation. It can contain exact rationals
or the exact values of accepted binary64 words. Compute

    eta = rhat + Phat v - v,
    b = er + E |v| + |eta|,
    e_i = b_i + sum_(j>i) Pbar_ij e_j.

All arithmetic and comparisons in this module use checked exact rationals.
At the final state e=b. If the error bound holds at later states, writing
x=V-v gives

    x = (r-rhat) + (P-Phat)v + eta + P x,
    |x_i| <= b_i + sum_(j>i) Pbar_ij e_j = e_i.

Reverse induction proves |V-v| <= e for every admitted physical model. This
proof does not use row normalization or a spectral-radius assumption. In
particular, a declared Pbar row sum greater than one is allowed on this DAG.

For candidate E and KEEP K at the one supplied root, form the exact difference
g=vE-vK and lower=g-eE-eK. The decisions mean:

- StrictlyPositive: lower > 0; the true candidate-minus-KEEP value is at least
  this positive rational for every model satisfying all supplied premises.
- NonInferior: lower = 0; the same conditional statement is nonnegative.
- Inconclusive: lower < 0; this sufficient bound does not establish
  noninferiority. It does not establish a regression.

No stored rounded subtraction is substituted for g. This API presently accepts
one root, not an initial distribution. Extending it to an initial distribution
would require a separate declared and exact nonnegative weighting operation.

## 3. Why eta cannot be omitted

The second public control has one terminal node with two legal actions:

    KEEP: rhat=0,       saved v=0,    reward error=1/64;
    EDIT: rhat=-1/8,    saved v=+1/8, reward error=1/64.

There are no transitions. All values are exact dyadics; +1/8 is also imported
from its original binary64 word. An incorrect guard that omits eta would return

    g-erE-erK = 1/8-1/64-1/64 = 3/32 > 0.

But etaE=-1/4, eE=17/64 and eK=1/64. The correct lower bound is -5/32.
The true candidate reward is in [-9/64,-7/64], and KEEP is in [-1/64,+1/64].
Every one of their four independent corner differences is negative. Thus the
incorrect guard would certify a candidate that regresses at every model in
this public product set. A negative correct lower bound is still reported as
Inconclusive; the independently enumerated corners establish the regression
only for this manufactured example.

## 4. Independent reward/transition/fee control

The first control uses a two-state graph with one nonzero transition. For KEEP,

    rhat=(1/5,1), v=(3/5,1),
    Phat_01=1/2, E_01=1/10, Pbar_01=3/5,
    er=(1/20,1/10).

Hand algebra gives eta=(1/10,0), b0=1/4, e1=1/10, e0=31/100.
Candidate instead has rhat0=1 and v0=7/5, with the same bounds and residual.
Consequently g=4/5 and lower=9/50.

The independent physical-action oracle directly evaluates

    V = base_reward + noise + p * (terminal_reward - fee),

using base rewards 3/10 and 11/10; noise=+-3/100; p in {2/5,3/5};
terminal reward in {9/10,11/10}; fee=1/5. Its immediate reward is
base_reward+noise-p*fee. Hence its nominal reward is
base_reward-(1/2)*fee and its reward bound is exactly

    3/100 + (1/10)*(1/5) = 1/20.

This covers probability-fee coupling; moving the fee outside the weighted sum
would change the task. The direct oracle does not call the guard recurrence or
use its saved values. It computes eight values per policy and all 64 paired
corner differences. The exact KEEP range is [11/20,87/100] and candidate range
is [27/20,167/100]. Because the direct expression is multi-affine in the bounded
parameters, checking its corners also checks its extrema on this particular
public box. This is a control construction, not a general uncertainty estimator.

A second call within the same control loosens only Pbar_01 to 3/2. The correct
root error becomes 2/5 for each policy and lower becomes zero. This is a
noncontraction control: it must remain a valid NonInferior result.

## 5. Representable arithmetic domain

R is the unchanged canonical checked-i128 rational primitive from the completed
public event module, identified separately in the protocol. Its numerator
magnitude and positive denominator are at most i128::MAX. The excluded i128::MIN
magnitude, a zero denominator or any overflowing intermediate returns an error.

The binary64 importer reads sign, exponent and significand as integers. NaN and
either infinity are rejected. Both zero signs represent exact zero. Powers of
two are removed from the significand before admission. Finite words whose
reduced numerator or denominator exceed the declared i128 domain are rejected,
including subnormals too small for that domain. This is deliberately not a
claim to support every finite IEEE word.

No host floating-point addition, rounding mode or gradual-underflow behavior
is used in scientific decisions. There is no cast of a floating result back
to a rational. The original primitive does not cross-cancel before every
multiplication/comparison, so an intermediate may overflow even if the final
mathematical reduced result would fit. Such a case is a conservative refusal,
never an approximate fallback. All successful returned rational operations
are exact within the explicit checked domain.

## 6. Admission, stable actions and complete support

The public API accepts at most 32 states and 16 declared legal action identifiers
per state. State identifiers are unique, legal lists sorted and duplicate-free,
and every matrix is complete N by N. Input allocation belongs to the caller;
this module is not an untrusted-file parser. The controlled execution bounds
its process memory independently.

Each policy's actions must be legal and equal its separate fixed_over_set_actions
declaration. A missing stability declaration is refused. This does not prove
that an uncertain neural head retains its argmax. A future caller must establish
that fact, including its legal-mask and tie semantics, before using the
conditional certificate. No action is selected or changed by this module.

For each transition entry, the interval

    [max(0, Phat-E), min(Pbar, Phat+E)]

must be nonempty. This prevents an obvious vacuous per-entry certificate.
It does not prove global consistency of all physical-model relations; the
nonempty-joint-set declaration remains necessary.

There is one additional check before either envelope. If candidate and KEEP
select the same action at the same shared physical state, their actual reward
and each outgoing actual transition must describe a common quantity. Their
reward intervals must therefore intersect. For every outgoing entry, require

    max(0, PhatE-EE, PhatK-EK)
        <= min(PbarE, PhatE+EE, PbarK, PhatK+EK).

Both error arrays and both upper bounds participate. Disjoint reward intervals
or disjoint transition intervals cause an admission refusal even when each
policy's interval is separately nonempty. A single same-action public fixture
isolates these two refusal branches. This is only a necessary entrywise
condition; it does not establish joint feasibility, correlations, policy
stability or external coverage.

Correlation between the candidate and KEEP uncertainties is allowed. Adding their separate error
bounds is conservative over a common joint set, not an independence assumption.

## 7. Failure and work records

A fresh Progress is required for every call. Admission precedes either envelope.
Completed rows are retained in reverse-topological completion order as they are
computed. Attempted binary64 imports and the three matrix-product families are
counted before the corresponding operation. A budget, arithmetic or input
error returns Err; it does not return an acceptance certificate. A final budget
check precedes returned_certificate=true. Partially completed work is not
labeled successful and a reused Progress cannot conceal the earlier attempt.

The four public tests cover the two positive/counterexample constructions,
15 explicit malformed or missing-premise cases, a controlled stop after a
retained row, refusal to reuse that progress, binary64 boundaries, NaN/infinity,
out-of-domain finite inputs and integer overflow. These are necessary new
controls, not reexecution of earlier neural or CTMC studies.

The outer wrapper records compiler identity, compilation and one four-test
process separately, reaps each stage through the original owner, and only
archives after known cleanup. Inner, outer and provider timings are nested and
must not be added. Exact arithmetic in controls is new scientific verification;
original model calls, uncertainty-estimation calls and event-study reruns are
zero. Primitive integer operations are not individually counted.

## 8. Practical boundary

This implementation supplies a conditional arithmetic guard. It does not
supply real er/E estimates, a confidence set, argmax-stability evidence,
history-complete states, checkpoint provenance, persisted transactions, a
rollback mechanism or permission to deploy a candidate. It does not enlarge
the existing 85-feature/H49 schema or repair a missing first-hit state.
No original checkpoint, fresh world, broker or production service is involved.
