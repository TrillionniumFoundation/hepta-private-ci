# Saved-score total ordering — DRAFT, not executed

## Fixed question

Compare exactly the two authenticated, already-returned score arrays with shape (306,6). The body never calls a neural model, sigmoid, exp, graph builder, evaluator or DP. It does not compute score differences in floating point. It parses only scores.npy. The prior diagnostic is bound as opaque original bytes; its old FAILED conclusion is neither changed nor reinterpreted.

## Numeric ordering

For every finite binary64 word w, normalize either sign of zero to one common key. For a nonnegative nonzero word use w OR 2^63; for a negative word use bitwise complement within 64 bits. For finite words these integer keys preserve numerical less-than/equality/greater-than. Both infinities and every NaN payload are refused. Original words are retained as 16-digit hexadecimal strings, avoiding a JSON/JavaScript 53-bit integer round trip.

For each row and each pair i<j, the lowest-index pair winner is i exactly when score_i >= score_j, otherwise j. All 15 pair winners agree between arrays if and only if lowest-index argmax agrees for EVERY common nonempty subset of the six actions. Necessity uses the two-element mask {i,j}. For sufficiency, the winner of a finite masked maximum is precisely the unique action that wins against every other member under the strict total priority defined by (numeric score, lower index).

Complete weak-relation equality is stronger and separately reported. For example, old [0,0] and new [1,0] have changed relation but the same lowest-index winner for every subset of those two coordinates. Do not require weak equality as if it were necessary for mask-independent action equality.

If the application uses only a restricted graph mask family, agreement of all pair winners remains sufficient but is not necessary. This body does not inspect that mask family, state order, edges, occupancy or NDU. The result is conditional on the already-authenticated row correspondence supplied by the original diagnostic.

## Retention and work

Exactly 3 whole inputs authenticate; exactly two scores.npy members are decompressed and CRC-checked, each has 1,836 finite words; exactly 4,590 pair records are produced in row/i/j lexicographic order. Other NPZ members are inventoried but not decoded or separately CRC-certified. Every pair record carries its four original words, two relations and two winners.

Caller-owned work distinguishes attempted/returned/emitted records. Each emission precedes a budget checkpoint. Any failure retains the work and emitted prefix; no retry or altered family is authorized. The caller must add an ordinary qualified owner, complete file retention, final budget/exit gates and a new explicit request identity. This DRAFT has no CLI, owner, execution authority or completed controls.

## Planned public source checks — NOT RUN

1. Words for -1, -0, +0, +1, smallest positive/negative subnormal and largest finite values demonstrate the ordering and signed-zero rule. NaN and infinities refuse. The case old pair [0,0], new [1,0] proves relation equality is stronger than winner equality.
2. A pair reversal proves necessity using its exact two-action mask; a tie toward the lower index tests the boundary. In the six-action fixture, compare all 63 masks only in a separately authorized toy control, never by adding forwards or masks to the private 4,590-pair body.

## Scope

No result yet. No source qualification, hard isolation, provider completion or numerical operation costs are implied by writing this module. Suggested body limits 2 CPU seconds / 5 wall seconds are cooperative checkpoints pending binding by the ordinary owner. No previous score gate becomes PASS from this different, independently declared ordering question.
