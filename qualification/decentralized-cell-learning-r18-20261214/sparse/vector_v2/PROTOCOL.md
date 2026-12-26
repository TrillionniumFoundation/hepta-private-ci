# R18 support broadcasting candidate v2

Written after the retained v1 correctness and state-only observations, before
implementing or executing v2. This is an adaptive implementation choice on the
same exposed data, not an independent confirmation or new model-quality sample.
The v1 frozen files, all 30 timing runs and negative target-width results remain.

V2 changes only SparseIntegerRidgeState._increments. It inherits v1 complete
validation, owned supports/labels, deferred state mutation and the original
R17 constructor/moments/witness. Pad a chunk's supports to its maximum length,
form all pairs with integer broadcasting, retain only two-valid-support pairs,
and use integer bincount without weights. Build RHS indices directly from the
concatenated owned supports and repeated labels. Padding never contributes.

Select chunk row count from the entire operation's maximum support length so
that each padded pair array has at most 262,144 entries. Width<=128 keeps the
single-row case bounded; all-empty supports return zero deltas. Multiple pair,
mask and concatenation arrays still have real storage costs. This cap is not a
total process-memory bound or a claim that dense inputs become cheaper.

Correctness follows from one-to-one mapping of each valid pair to its original
support pair. All count bounds and insertion/removal induction are unchanged.
Before timing, repeat the fixed v1 independent small oracle, matched rejection
and full five-width 15,607-row state checks with the checker receiving the two
explicit state factories. Retain v2 source identity and every failure.

The state-only comparison is unchanged dense versus v2, three repeats at widths
1/8/64/256/65,536, randomized arm order with seed 18024. Keep all runs. Loading,
source/event-index preparation, validation, support construction/storage,
insertion, deletion, snapshot copies and outer execution remain accounted for.
Do not combine v1/v2 runs across executions into a paired time ratio. Primary
target is width256; width8 and all other declared widths are retained controls.

This stage does not run Direct or cloud timing, does not change candidate
solving or certificates, and does not claim BP or end-to-end model speedup.
An actual Direct comparison, if justified, needs its own frozen execution
record with the existing complete timing and output-equality checks.
