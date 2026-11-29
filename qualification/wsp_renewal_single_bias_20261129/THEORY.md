# Complete represented-bias optimization for one original Q147 coordinate

This component answers a narrow optimization question: with all other 146 Q
coefficients, all hidden rows, all fixed terminal scores, masks and graph laws
unchanged, what is the best represented bias in the original full-Q ball that
does not reduce any supplied world's incumbent initial value?

It is an exact conditional finite-policy optimizer. It does not run gradients,
fit a surrogate, modify a checkpoint or claim a global Q147 optimum. The initial
qualification uses public synthetic controls only. Actual checkpoint execution
requires a separately frozen, cost-accounted source and runtime contract.

## 1. Why the last bias coordinate is special

The pinned NumPy 2.3.5 contiguous binary64 sum of 49 products uses eight lanes
over the first 48 products, a fixed combination tree, then the last product.
For an exact +1 hidden bias, that product is the represented bias b. The outer
default reduction accumulator is +0. Under nearest-even, gradual underflow, the
qualified dispatch and finite arithmetic, the score is

q_k(b) = RN(+0 + RN(c48 + b)).

The carry c48 must be reconstructed from the actual first 48 products and
original reduction tree. It cannot be recovered by subtracting the old bias
from an already rounded logit. For c48=1, old b=2^-53 and new b=3*2^-53, the
actual new score is 1+2^-51 while old_logit+(new_b-old_b) gives 1+2^-52.

The outer +0 makes the score zero positive in this profile. It does not erase
the distinction between the two parameter zero words. A KEEP selection retains
the exact incumbent word. Baseline score-bit equality is checked for every row,
but that equality alone does not prove the decomposition away from the baseline.
Actual source, hidden-product, dispatch and floating-environment authentication
remain external premises.

Primary source:
[numpy/numpy v2.3.5 loops_utils.h.src](https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/umath/loops_utils.h.src)
and
[loops_arithm_fp.dispatch.c.src](https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/umath/loops_arithm_fp.dispatch.c.src).
The independently recorded static lemma review is at
[hepta-runtime 5d4355f](https://github.com/TrillionniumFoundation/hepta-runtime/blob/5d4355f890ac95b3b0225758b2e68e6f4c9ba622/qualification/renewal_q147_interface_20261129/BIAS_EVENT_REDUCTION_STATIC_REVIEW.json).

## 2. Exact maximal represented radius interval

The current original-Q study admits ||Q-Q0|| <= ||Q0||/2. Because the other
146 coefficients equal Q0 exactly, the scalar slice is

4 (b-b0)^2 <= sum_(all 147 coefficients) Q0_i^2.

Every quantity in this predicate is an exact rational interpretation of stored
binary64 values. Ordered finite binary64 keys permit two monotone searches for
the lowest and highest admissible words. No rounded square root defines the
boundary. Negative zero precedes positive zero and both are kept in the domain.

This result is invalid if other coefficients have already consumed radius and
the consumed norm is omitted. This module is intentionally for a single original
coordinate; it cannot be chained while silently resetting the original ball.

## 3. One state has at most one action event

Let r be the lowest-index maximizing unedited legal action with fixed score m.
If the edited action k is legal, it wins exactly when q_k(b)>=m for k<r, or
q_k(b)>m for k>r. Otherwise the winner is always r.

For the weak case, the real addition threshold is (prev(m)+m)/2, included iff
m has an even least significand bit. For the strict case, replace the target by
next(m), giving (m+next(m))/2, included iff next(m) is even. Subtract c48 in exact
dyadic arithmetic, then find the first represented b satisfying that threshold.
The implementation qualifies both that word and its immediate predecessor using
the actual scalar addition, as well as the exact rational quantization bracket.

Predecessor and successor spacing differ at powers of two. Signed zero,
subnormals and maximum finite endpoints require explicit handling. Both admitted
bias endpoints are scored for every row; monotonicity then establishes finite
scores throughout the interval. If an endpoint overflows, the entire query is
rejected. This implementation does not silently optimize a smaller finite region.

## 4. Complete joint event enumeration

Collect every interior event from every state of every supplied graph, including
states unreachable under the incumbent. Sort and group by the represented bias
word. All switches with one threshold happen simultaneously, across all worlds.
Only after applying the entire group may the new policy value be evaluated.

Between consecutive events every legal selected action is constant. Exact DAG
policy evaluation therefore gives a constant initial value vector throughout the
cell. Initially evaluate all worlds; after an event reevaluate only worlds that
had a state switch. This skips no value-changing world. Zero-weight worlds still
participate in the all-world non-degradation gate.

For each safe cell, compare the exact weighted objective. Within a cell choose
the word nearest b0; equal objectives prefer the smallest exact displacement,
then the original word, then the ordered key. The incumbent-containing cell is
always feasible and is explicitly required to be visited. Consequently complete
enumeration returns the global optimum of the declared one-coordinate problem,
with no incumbent loss on any supplied world. Incomplete enumeration returns no
optimum certificate.

This is different from a preselected grid such as the old
[125-point three-bias study](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d0120e208ed81515837a7530c9f6943af03e87f/tools/hcsn/wsp_20261104/ndu_value_grid/run_value_grid.py).
That study optimizes its finite supplied grid. Here event coverage accounts for
every finite binary64 word inside one exact scalar slice. Neither claim implies
generalization or a global multi-parameter optimum.

## 5. Verification, costs and limits

The certificate binds the complete canonical inputs, this implementation and the
pinned exact graph validator. Replay independently recomputes the complete sweep,
including thresholds and all DP values; only its separately recorded work ledger
is excluded from equality. A short event digest is an identity, not a substitute
for replay. No input hash asserts ownership or deployed arithmetic authenticity.

Limits are 32 worlds, 20,000 total states, 32 MiB canonical inputs, 64 KiB returned
certificate and 8192 bits for bounded exact scalar results. The pinned six-tick
DAG validator bounds outgoing outcomes. These are research computation limits,
not a hostile-Python sandbox or a cap on every temporary allocation.

Work counters include radius predicates, exact threshold comparisons, scalar
score evaluations, graph validations, attempted/completed exact DPs and nodes,
state switches, event groups, cells and attempted/completed sweeps. Partial
counters survive ordinary exceptions. A callback interrupts the scan but cannot
turn a partial incumbent into an optimum certificate.

Model-derived scalar score evaluations are real computation. Any future actual
study must charge carry extraction, those scores, all failed work, exact replay,
candidate serialization and full deployed validation. No new full forward in
this core means neither zero inference work nor zero optimization cost.

The 13 controls cover nearest-even boundaries, both zero words, subnormals,
overflow, the old-logit shortcut, maximal radius endpoints, a complete improvement,
all-world safety with zero objective weight, simultaneous-switch false policy,
exact KEEP bytes, non-incumbent equal-zero distance ties, the final certificate
size including its completed ledger, forged replay/source scores and interrupted work. These are
synthetic finite controls, not an observed Checkpoint improvement.

## 6. What a result would and would not close

A qualified improvement would establish one safe original-GEN coordinate edit,
subject to deployed candidate validation. A qualified KEEP optimum would exhaust
that one coordinate under these constraints. It would not establish that state
representation, Belief, Call/Put or First-Passage/Reset is correct. A different
coordinate, a joint edit, a different model family or new data can behave
differently. NDU adoption also requires utility-unit computation cost and an
independent evaluation contract; this module does not supply those decisions.
