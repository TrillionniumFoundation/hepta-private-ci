# R18 exact binary sparse-state protocol

Frozen before implementing or running this package, 2026-12-14. This is a new
local numerical component, not a retry of any earlier unknown cloud submission.
R17 sources, outputs, protocols and receipts remain unchanged.

## Question and fixed comparison

Does a support-index histogram reduce the cost of exact binary G/T updates,
including validation, index construction, owned storage, membership and deletion?
The comparator is the pinned R17 Engine A IntegerRidgeState, whose add/remove
are inherited unchanged from the R16 reference. Both maintain G=lambda I+X'X,
T=X'Y, exact integer sample identities and one version increment per valid call.
No float arithmetic, candidate solver, certificate, reward or owner is changed.

The candidate inherits the reference constructor, public moment-copy behavior
and R17 A witness. Only add/remove and their private row representation change.
It retains each binary row's independently owned support and integer label.
For support S, a valid insertion contributes +1 to all G[i,j], i,j in S,
and to T[i,y], i in S. Removal subtracts those saved contributions. Integer
bincount without float weights aggregates flat Gram/RHS indices. Temporary
Gram-pair indices are split into blocks of at most 262,144 entries; an admitted
row has at most 128^2 entries. Dense all-one input is supported, not discarded.

The exact inherited input rules remain: widths 1..128, outputs 2..64, integer
ridge 1..1,000,000; nonempty unique integer IDs excluding booleans; integer binary
rows; labels in range; at most 65,536 IDs per operation and 1,000,000 live IDs.
Validation order and exception classes/messages follow the reference. The full
operation is validated and its owned supports and local deltas are built before
live state mutation. Invalid calls leave G/T, membership, owned rows and version
unchanged. This does not claim crash-atomic persistence or protection from OOM.
Input arrays and returned moments must not alias retained live state.

Induction on accepted operations gives exact G/T equality. Every live statistic
is a nonnegative count at most N; only a Gram diagonal adds lambda. Valid removals
cannot subtract a row twice or remove an absent identity. N+lambda<=2,000,000
fits int64. Each per-batch histogram count is at most 65,536. All flat indices
are formed in a sufficiently wide integer dtype before multiplication.

## Predeclared verification

1. Independent Python-integer direct reconstruction on small live row sets,
   at every accepted operation, against both dense and sparse states. Include
   random add/remove sequences with seed 18021, zero/all-one rows, empty state,
   negative/large legal IDs, copied inputs and copied moment snapshots.
2. Matched invalid inputs: duplicate/live/missing IDs, boolean/noninteger IDs,
   empty calls, shape/type/nonbinary/label errors, bounded-batch rejection,
   and no mutation after rejection. Exercise uint8 count 600, width 128 and
   maximum labels/ridge. The live-count cap may be checked with a marked
   controlled dictionary fixture; it is not a million-row stress test.
3. Reconstruct the pinned 15,607-row dataset with the existing loader. Replay
   the unchanged stream at widths 1, 8, 64, 256 and 65,536. Compare G/T, live
   identity membership and version after every event; independently rebuild
   full dense moments at the 88 insertion/source-withdrawal boundaries. The
   last width inserts all rows in one call and removes each source in one call.
   A source is an existing stream grouping, not a new withdrawal authority.
4. Compare witness outputs on small states using the same fixed Q24 candidate;
   replay old witnesses after later state changes to check snapshot isolation.
   No new model-quality or real-user outcome is inferred.

## Measurement and interpretation

Freeze implementation hashes before execution. Record failed attempts without
overwriting their receipts; changed implementations get separate identities.
Initial work is local qualification, not a large cloud benchmark. A later
HeptaRuntime Colab/Kaggle run must use a new experiment identity and the frozen
implementation; it must not replay any original unknown Kaggle request.

Use common loaded raw inputs and identical prepared event lists. Separately
record input/source verification and loading, event/source-index preparation,
state construction, insertion, deletion, snapshot copies and outer CPU/wall.
Support construction and owned-row allocation stay inside insertion timing;
regeneration and member deletion stay inside removal timing. Do not benchmark
prebuilt candidate-only support indices while charging the dense arm raw input.
Structural byte counts, if reported, are not process resident-memory evidence.

Prepare a fair Direct comparison by replacing only its in-process state factory;
the pinned solver, quantizer, witness, event order, actions and refusal semantics
remain fixed. For widths 8 and 256 use three repeats, seed 18022 to randomize the
two arms' order, and retain every run and full prediction/proposal/status arrays.
State-only timings, if executed, use three repeats and seed 18023 for both arms
at the five declared widths. Do not infer Direct or BP speedup from state-only
time or the prior 49.23x nonzero Gram term ratio. No best-run selection.

All results refer to an already exposed historical panel. Negative performance,
unchanged costs and unsupported profiles remain valid reportable outcomes.
