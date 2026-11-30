# Full recorded-oracle alias audit

## Existing work and the precise remaining question

PR 7484, immutable result commit `0234243f86f5088d0b6fd038661c2dca0369c785`,
already counted all 72,374 original GEN rows. Its mathematical check formed
optimal-action-set intersections only on states proved necessary for every
upper-attaining policy: 1,350 rows in total, including 251 for fit 53. Its oracle
was also the exact fixed-terminal-family Bellman oracle, computed by
`optimal_support.prepare`. It reported no obstruction for that sufficient test.
Nothing here repeats those DPs or revises that negative result.

The new question concerns **every original state**, including states that no
initial-optimal policy need reach, and the already recorded unrestricted
`graph.qstar` and `graph.optimal_values`. It asks whether any deterministic action
rule over the supplied full representation can choose a recorded maximizing
action at every state. This is a different, weaker-in-practical-consequence
representation question. It is not a test of achievable initial NDU.

## Exact objects

Work separately within each of the original parents 11, 23, 37, 53 and 71.
The full key is the concatenation of 49 little-endian binary64 hidden words,
three retained KEEP terminal-score words for actions 0, 4 and 5, and the six-bit
legal mask: 417 bytes. Group by the entire byte string, never by a hash. Preserve
signed zero and every subnormal bit. A reported SHA is only an identity label.

For row s, read the six recorded binary64 action values q_s,a and recorded value
v_s. Check finite words, a nonempty legal action set L_s, and

    v_s = max_{a in L_s} q_s,a.

All equality and subtraction for this condition and the following quantities use
integer-decoded dyadic rationals. There is no epsilon, near-duplicate clustering,
selected argmax label, recomputed Bellman pass or fitted quantity. Define the
complete set O_s = {a in L_s : q_s,a = v_s}. In particular, two rows whose
lowest-index maximizers differ may still have intersecting complete O_s.

Every group G has the same legal mask. Let

    I_G = intersection_{s in G} O_s,
    delta_G = min_{a in L_G} max_{s in G} (v_s - q_s,a).

The implementation enumerates at most six actions and takes exact finite
minima/maxima. Calling this operation a numerical optimizer or a new policy DP
would be incorrect.

## What a conflict proves

All recorded regrets are nonnegative. For this finite action alphabet,
I_G is empty if and only if delta_G is strictly positive. The reverse direction
follows because delta_G = 0 supplies one common action whose regret is zero at
every row; the forward direction follows because each action has a strictly
positive regret somewhere, and the minimum is over finitely many actions.

Conditional on identical row-local numerical evaluation and a fixed tie rule,
equal complete inputs force one common selected action. Therefore a conflicting
group rules out exact reproduction of **all recorded statewise oracle choices**
by that representation. Whatever common action is selected, some row has
recorded regret at least delta_G. Every duplicate group, including compatible
ties, is retained. An intersection witness is also recorded, but the study does
not stop at its first conflict.

The row-local premise is explicit. Full417 contains the fixed B terminal scores
and supports fixed-B Q147 readout reasoning; it does not certify arbitrary
history-dependent policies, graph-level inference, stochastic action rules or
a changed encoder. Conversely, a nonempty intersection does not prove that any
linear head, finite-radius head or particular floating-point implementation can
realize all groups simultaneously.

## What it does not prove

These exact rationals represent the **stored binary64 values**, not an exact
Bellman solution reconstructed from the original edge weights. Floating-point
roundoff in the original qstar computation is not removed by converting its
output words to Fractions. We do not use a performance-difference identity here,
do not multiply delta_G by any occupancy, and do not claim an initial-value gap,
an inability to improve KEEP, necessary reachability, or a global optimum.

In particular, non-normalized stored edge probabilities do not enter this local
algebra. No normalization is applied and no probability mass is invented. A
state may be unreachable; it still belongs to this all-state diagnostic, and its
conflict alone says nothing about initial utility.

An unavailable terminal direction under frozen B can make the actual family
more restrictive than the legal action set used here. This audit intentionally
does not recompute that restricted oracle or upgrade compatibility into family
feasibility. The original fixed-B necessary-support result remains separate.

## Sources, ownership and execution

Authenticate the entire original protocol and its 170 objects. Original model
containers are hashed but never decoded. Authenticate the retained calibration
owner/process receipts, the complete 13-member archive and every member SHA;
verify all 2,445 committed frame headers, but decode only the 160 KEEP_SCORES
payloads. Original graph state-order hashes and H row slices bind every group
member to one predeclared row.

Run once under the existing, unchanged `9bc0f7b6...` single-science owner with
120 CPU / 150 wall bounds. The body reserves 110 CPU / 130 wall and writes
bounded failure prefixes. Zero forward calls, zero Bellman/policy DPs, zero
gradients, zero parameter edits, zero new worlds or entropy. Only synthetic
algebra/archive controls precede this new actual audit; prior scientific or
owner controls are not rerun. Actual execution requires frozen source/protocol,
the same external waited exit, complete archive validation and cleanup evidence.

Public results contain aggregates, exact scalar gaps and commitments. Private
group records retain the row references, complete optimal sets and original
qstar/value word commitments. No checkpoint arrays are published.
