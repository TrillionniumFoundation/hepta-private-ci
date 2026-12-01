# Sigmoid dispatch difference: independent finite-graph specification DRAFT

Status: mathematical derivation and source inspection only. No private array,
encoder, head, graph construction, DP, optimizer or new numerical control is run.
This does not change the failed old exact-word qualification or its thresholds.

## 1. Why a new specification is necessary

The supplied observation from root is: on one retained world with 306 states,
H49 and all four raw readout words agree; eight belief rows differ by at most
two reported ULP, and seven rows in each terminal score column differ by at most
16 reported ULP. Old AVX512_SKX versus new AVX2 exp dispatch was observed by the
other study. This note has not independently read those private arrays.

A maximum observed ULP difference on that finite sample is not a bound on future
rows, models, heads or dispatch inputs. A ULP count also needs an exact definition
at binade boundaries, signed zero and subnormals. For the proposed finite-point
specification, use exact dyadic differences of the complete retained words, or
explicit ordered-word predecessor/successor endpoints. Do not silently interpret
"two ULP" as a universal constant absolute error.

Keep the original result WORD_IDENTITY_FAILED. A separately named and preregistered
specification may instead certify action identity or a finite-graph utility
interval. It must bind new source/profile/input identities and preserve the old
failure. It must not inherit the public homogeneous toy's Qstar binding.

## 2. Pinned operator semantics

The inspected original source is:

TrillionniumFoundation/hepta-private-ci,
def96748960a30eaf917bd43a368cfddddfd547f,
tools/hcsn/wsp_20261122_next/vendor/value_graph.py,
11788 bytes / a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118.

strict_scores computes the four raw readout columns in 256-row chunks. Its
belief is RN64(1 / RN64(1 + exp_dispatch(-clip(raw_B,-700,700)))). Its six columns
are STOP=0, the three raw continuation columns, CALL=RN64(1-2*belief) and
PUT=RN64(2*belief-1), in IDs 0,1,2,3,4,5. Each displayed arithmetic operation
retains the source's separate array-operation order; exp itself has no assumed
correct-rounding or universal ULP theorem here.

evaluate masks illegal actions with -infinity and selects lowest-index argmax.
The policy value uses stored graph terminal rewards, not predicted belief scores.
At a continuation node, in stored edge order, it starts +0 and performs
  sub = RN64(V_after - fee)
  mul = RN64(probability * sub)
  total = RN64(total + mul)
for each nonzero stored probability. Occupancy is then propagated in original
topological/edge order. Scores enter utility through action selection.
Belief diagnostics additionally use the changed scores, so equal policies do
not imply every diagnostic field or every retained array is equal.

The proposal therefore requires exact full state-key/order, mask, edge-order,
probability, fee, terminal-reward and initial-index binding. Equal H/raw4 on
one authenticated frame alone does not establish all these graph premises.

## 3. Exact finite-point score comparison

Let s0(s,a) and s1(s,a) be the represented old/new binary64 score values,
interpreted as exact dyadics, with the same legal action set L_s.
When both retained score matrices exist, the least ambiguous check is simply
to compare their actual masked argmax action IDs with the original lowest-ID
tie rule. It requires no tolerance and no new forward.

For a reusable interval certificate, take exact nonnegative e_sa such that
|s1(s,a)-s0(s,a)| <= e_sa for every legal action on the complete claimed domain.
With H/raw4 identity, the first four score columns have zero discrepancy;
the terminal columns must use their actual observed words or a separately
proved enclosing map.

For the old winner a, write l_a=s0(s,a)-e_sa and u_b=s0(s,b)+e_sb.
The following tie-aware sufficient conditions certify a for every score vector
in the box:

* l_a > u_b for every legal b<a;
* l_a >= u_b for every legal b>a.

All differences and comparisons are exact, or outward rounded. Equality at a
smaller competitor is not certified. Signed zeros are numerically equal and
the original action-ID tie rule still applies. The box condition is sufficient,
not necessary: terminal-column correlation can make an independent box loose.
A failed margin certificate is UNRESOLVED, not proof of an action change.

A conservative possible-action set can remove a only if a competitor b is
guaranteed to defeat it: l_b>u_a, or l_b>=u_a with b<a. Keeping extra actions is
safe; removing one by an unproved ULP or rounding assumption is not.

## 4. Use the actual belief-to-terminal map

For finite represented p in [0,1], multiplying by two is exact binary scaling
and cannot overflow. Let T(p)=RN64(2*p-1). CALL and PUT have opposite numeric
values, apart from irrelevant signed-zero words. They should preferably be
treated as one joint one-dimensional map, not two independent uncertainties.

If p lies in an authenticated represented interval [p_lo,p_hi], monotonicity of
the separately rounded operations gives:
  PUT in [T(p_lo), T(p_hi)]
  CALL in [-T(p_hi), -T(p_lo)]
as numeric intervals. Endpoint evaluation must itself be exact/qualified
rounding, not an arbitrary unrecorded NumPy dispatch.

If both old/new p words and terminal words are retained, their exact observed
differences are stronger and simpler than an a priori error estimate.
Otherwise a generic bound is
  |T(p1)-T(p0)| <= 2|p1-p0| + rho_sub(p1) + rho_sub(p0),
where rho_sub(p) <= u64*|2p-1| + eta64 under the stated RN-even/gradual premise.
For p0,p1 in [1/4,1], the subtraction is exact by the binary subtraction
closeness condition, so both rho_sub terms are zero. This conditional shortcut
does not apply to all [0,1] without qualification.

No universal error bound on exp_dispatch is inferred from the current rows.
An independently certified real-exp enclosure would be a separate algorithm,
cost and source qualification. It is unnecessary for the finite retained-word
comparison described here.

## 5. Why even two terminal-score ULP do not bound NDU

Consider a public abstract DAG with two states and no fee. At the root,
READ (ID2) leads with weight1 to a child returning reward+1. The root's PUT
(ID5) is a terminal action returning -1; STOP returns0. Other scores are lower.
Let unchanged READ score be 1/2+2^-53. Let old belief be 3/4 and new belief
3/4+2^-53. These beliefs are one binary64 ULP apart. The terminal PUT scores
are exactly 1/2 and 1/2+2^-52: two score ULP apart.

Old READ wins strictly; new PUT wins strictly. Policy utility changes +1 to -1,
a loss of2. This is a counterexample to an implication from an ULP-only score
contract to a small task-value loss. It is not a claim that these particular
words occurred in the private observation or a proof about a particular exp
implementation's reachable error pairs.

The reason is structural: the learned scores are not authenticated Qstar.
An unchanged continuation score close to a terminal score can have a large
true value difference. The current public homogeneous pointwise certificate
avoids this only by explicitly binding every ideal legal output to the same
exact Qstar. That premise cannot be silently imported into the original H49
readout.

## 6. Zero-loss policy-equivalence route

If every selected action on the full finite graph is identical and the stored
graph and ordered-DP arithmetic profile are identical, reverse-topological
induction makes all value words identical: terminal assignments are identical;
every continuation executes identical sub/mul/add operands in identical order.
The same forward induction applies to occupancy. This gives utility equality
under that source/arithmetic contract without relaxing a threshold.

A weaker initial-value-only condition suffices: policies agree on the entire
positive-support closure reachable from the initial state under the reference
policy. Then the new policy reaches exactly the same closure. Differences only
outside it cannot affect the initial value. Determine this closure structurally
from stored nonzero nonnegative edges, not from a rounded occupancy==0 test:
underflow can hide a mathematically positive path.

This conclusion does not make all belief diagnostics, scores, or unvisited-state
values identical. This weaker initial-value claim also assumes the complete
execution remains finite and does not trigger another full-domain admission or
report guard. Initial-value identity alone is not whole-report or whole-job
acceptance. If the actual new DP has not been run, report the conclusion as a
source-bound identity implication, not observed reexecution or an extra completed
DP count.

## 7. Direct ordered-F64 utility interval when actions may change

For each state let A_s contain every possible selected legal action under the
new independent score contract. The sets may ignore correlation between states
and between scores; that enlarges the policy family and makes the bound looser.

On the same finite DAG, define lower/upper value words by reverse topological
recursion. For terminal actions use the exact stored terminal word.
For a continuation action, apply the original sub/mul/add sequence and edge
order to the successor lower words for its lower result, and to successor
upper words for its upper result. Skip the same zero-probability edges.
At each state take the minimum lower action result and maximum upper action
result over A_s.

Because every stored probability is nonnegative and RN finite addition,
subtraction by a fixed fee and multiplication by a nonnegative value are
monotone, induction bounds the actual ordered-F64 utility of every policy in
the family. Row sums need not equal1. This is the earlier ordered-F64 monotone
envelope argument, not a new claim that real Bellman algebra equals F64 DP.

All endpoint operations must obey a qualified ordered binary64 implementation
or an exact integer rounding kernel. Nonfinite/NaN interval intermediates
remain unresolved; do not clip them into a purported finite certificate.
A conservative refusal is preferable to an invalid bound.

If the reference initial utility word is Vhat0 and the new lower word is L,
then the exact dyadic loss Vhat0-Vhat1 is at most Vhat0-L. If the reported
contrast itself is an RN64 subtraction, apply that same monotone subtraction
to the endpoint. A study mean, difference of F64 means, exact mean of stored
paired differences, or statistical e-process must retain its own frozen
aggregation semantics. They are not interchangeable.

This route needs a newly budgeted certificate computation if not already
retained. No such DP/interval evaluation is authorized or performed by this
derivation.

## 8. Exact finite-DAG PDI alternative and its prerequisites

Interpret the bound graph's finite stored probabilities, fees and terminal
rewards as exact rationals. For a continuation action:
  Q^pi0(s,a) = sum_j p_saj * (V^pi0(j)-fee_saj).
For terminal actions it is the stored terminal reward. Thus fees stay inside
their original edge probability; no textbook row-normalization shortcut is used.

For a fixed new policy pi define
  A0(s,a) = Q^pi0(s,a)-V^pi0(s)
  d_s = max(0,-A0(s,pi(s))).
The exact performance-difference identity yields
  V^pi0 - V^pi = (I-P_pi)^-1 (-A0_pi)
               <= (I-P_pi)^-1 d.
Since the graph is finite and acyclic, the inverse means the finite nonnegative
sum I+P_pi+...; it needs no stochastic-row or contraction assumption.
The recursive upper bound is L_s=d_s+sum_j P_pi(s,j)*L_j.

For an uncertain action set, a valid family bound is
  L_s = max_{a in A_s} [max(0,-A0(s,a)) + sum_j p_saj*L_j].
It can discard compensating positive advantages and be conservative.
If exact signed PDI contributions are retained, their actual signed sum may be
used under its own scope; all-state A>=0 is not made a necessary condition.

Alternatively authenticated Qstar gives local optimal regret
delta_s=Vstar(s)-Qstar(s,pi(s)) and the exact same propagation.
Cached graph['qstar'] binary64 numbers are not automatically exact Bellman
values; that identity needs its own certificate. Likewise one cannot replace
A0/delta by a learned score gap without a proved calibration enclosure.

A row weight2 amplifies a child loss1 into root loss2. In general the bound is
not max_s d_s. This matters even though the actual stored graph may have row
mass only slightly above1: use its actual nonnegative weights.

These exact-real-graph bounds do not by themselves bound reported ordered-F64
DP utility. If F64 value arrays are already retained, define the nonnegative
absolute local residual exactly as
  epsilon_s = |r_pi(s) + sum_j p_saj*Vhat_j - Vhat_s|,
where r_pi(s) includes the original edge-weighted fees for continuation and is
the stored terminal reward for terminal actions. Terminal actions have an empty
edge sum, so any terminal-assignment discrepancy is included as well. Propagate
  E_s = epsilon_s + sum_j p_saj*E_j.
A signed residual must not be substituted for this absolute quantity. Then add
both policies' initial E bounds to a real-graph loss bound. That is distinct from the direct F64 envelope above,
and its extra certificate work must be counted.

## 9. Minimal prospective contract, without changing old gates

A future source-bound checker may expose separate results:

1. OLD_WORD_IDENTITY_FAILED, unchanged history.
2. POLICY_IDENTITY_CERTIFIED on an explicitly pinned complete finite domain.
3. INITIAL_UTILITY_IDENTITY_CONDITIONAL_ON_ORDERED_DP, or independently
   observed utility-word identity if an actual new DP was authorized and run.
4. INITIAL_ORDERED_F64_UTILITY_INTERVAL for non-singleton possible-action sets.
5. EXACT_GRAPH_PDI_BOUND only with actual exact Vpi0/Qstar binding.
6. UNRESOLVED when required rows, graph identity, arithmetic or bounds are absent.

Admission must require all retained old/new source/model/input/profile pins,
complete shape/state-key/order/mask/edge/fee/terminal coverage, finite score
words, and the original lowest-ID tie rule. No new head, tolerance selection,
candidate revision or search is part of this proposal. A raw4 identity pass on
one world is not a complete32-world numerical admission.

Any acceptance against an existing mean/worst-loss/statistical threshold must
use the lower endpoint with the original comparator and aggregation. If the
interval straddles that threshold, the new claim is unproved. The old word gate
does not become a tolerance gate. No fixed threshold is chosen after observing
the discrepancy.

"Global" here means all states of the single explicitly bound finite graph or
finite family. It does not mean all inputs, all floating-point words, new-world
generalization, live trading profit or a complete production numerical profile.
