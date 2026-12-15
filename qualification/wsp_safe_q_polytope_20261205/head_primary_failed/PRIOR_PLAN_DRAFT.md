# Six fixed Q-head ablations — prepared, not executed

Status: DRAFT_NOT_SEALED_FOR_NATIVE_EXECUTION. No ablation model forward, optimizer,
new schedule, or owner call has been performed by this preparation.

## Fixed source and interpretation

Use original true-trained JSON SHA
`608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`,
the accepted safe-action candidate SHA
`325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747`,
and its full exact patch SHA
`64cd6baeb33d67f0f539941bb88271ca2b4e9904f31e103fdec622d7e384ff4c`.
Keep encoder, Belief, all nonnetwork fields, all original TRAIN64 public bytes,
and reference packet `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`
unchanged. No fresh64 observations enter this question.

The tensor layout is 4,324 little-endian binary64 words. Each head has 48
weights and one bias: WAIT = 4128..4175 plus 4320, READ = 4176..4223 plus 4321,
REPAIR = 4224..4271 plus 4322. The observed changed words are respectively
40, 29, and 10. In particular, the modified biases are WAIT and REPAIR;
READ's bias is unchanged. These counts are checked from all 79 exact word pairs,
not inferred from a rounded display.

## Fixed six candidates

For a head subset S, use theta(S) = theta(original) + sum over h in S of
the already frozen head displacement Delta(h). Implement this as copying exact
candidate binary64 words for selected heads and original words for all others;
do not recompute floating deltas and add them. Fixed order:

1. WAIT only — 40 changed words.
2. READ only — 29 changed words.
3. REPAIR only — 10 changed words.
4. Without WAIT — 39 changed words.
5. Without READ — 50 changed words.
6. Without REPAIR — 69 changed words.

The support blocks are disjoint. Therefore every subset automatically satisfies
the full candidate's L1, Linf, and L2 displacement upper bounds, but it does not
automatically retain the full policy's safety guarantee. Constraints comparing
two Q heads can cease to hold after a partial edit. All outcomes, including
negative root or state gains, must be retained. This six-component experiment
cannot establish a minimum number of changed parameters or a globally optimal
sparse edit.

## Intended fixed evaluation, pending resource coordination and final seal

Freeze source, all six serialized JSON hashes, all 64 input hashes, qualified
reader source/binary, and exact budgets before the first ablation call. Use the
same immutable reader `136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf`
with implementation `67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b`.
Fixed 32 ordered pairs per candidate: 192 calls, 384 model/world evaluations,
175,290 full causal states. No candidate selection, threshold adjustment,
retraining, new entropy, or resampling is allowed from the results.

Before dispatch require at least 1 GiB free disk in addition to any separately
promised concurrent task reserve. Proposed limits, to be finalized before seal:
one CPU, 2 GiB memory, 300 parent CPU seconds, 420 cooperative batch wall seconds,
480-second supervisor; each child 1 GiB address space, 35 CPU / 40 wall seconds,
8 MiB per output stream. Cap complete retained evidence at 768 MiB with 64 MiB
reserved for one in-flight request, compression, and the final failure receipt.
The parent CPU limit is not a bound on cumulative child CPU. These are admission
ceilings, not a request to keep work running until the deadline.

For every cached State, verify public/graph identity, original scores and legal
mask, hidden bytes, untouched terminal score words, actual native argmax/ties,
and each edited Q score. Recompute finite-graph policy values and coupled deltas
with the already qualified Fraction algebra. Report all 64 root gain intervals,
paired means, changed actions, sign of one-step baseline advantage, negative
states, unresolved states, and preservation separately. Compare each ablation
to original trained and to the already retained full edit without rerunning
the full edit. Any verification or resource failure remains an incomplete
ablation and must not be replaced by another subset or evaluation.

Mechanistic conclusions are limited to these six head masks and this TRAIN
reference. Positive complete-edit results already measured on TRAIN do not
constitute held-out generalization or market/NDU certification.
