# Fixed-set numerical Cell structure selection

This native mechanism compares exactly two declared structures: the base encoder
with no upstream Cell, and that same encoder followed by one pinned Cell's actual
action logits, fixed ReLU, and an affine downstream head. Both alternatives use
the original native ridge fitter. The selected structure is advisory and every
receipt retains `DENY_ALL`. This is neither arbitrary graph search nor learning
the upstream representation, and does not activate a production model.

## Declared objective and units

For each structure, the original fitter minimizes the sum of squared errors on
the supplied action/value targets plus lambda times the sum of squared distances
to the declared parent parameters. Bias is included. Uncertainty and abstention
remain frozen. The parent is reconstructed on the new canonical encoder basis
with zero weights in the added columns; an old feature batch is never relabeled.

After fitting, the canonical downstream artifact is serialized and cold-decoded.
Fresh candidate-generation batches are produced by actual encoder owners and
evaluated by the original integer head. Selection uses these Q24 predictions:

`J = SUM(task error²) + lambda * SUM(parameter drift²) + price * N * C_edge`.

There is no averaging. Action and value targets have equal weight. Lambda and
price are explicit Q24 inputs with no inferred default; lambda must exactly
match the original fitter's FP64 coefficient. Bounded Q24 lambda is exactly
representable as FP64. Multiplication/addition produces a checked Q72 score.
The original 64-feature and 256-row caps remain unchanged.

`C_edge` counts one unit per extra affine product-accumulate term or ReLU
comparison: upstream `d * (a_up + 2)`, ReLU `a_up`, and added downstream work
`a_up * (a_down + 2)`. It is zero for Direct. This arithmetic proxy is not total
FLOPs, energy, CPU time or wall time; hashing/copying and training are separately
included in measured work. Both candidates must finish successfully. Exact score
ties choose Direct. A failed candidate cannot silently produce a partial winner.

## Complete attempted work

Every candidate records its actual source/basis binding when constructed, expanded prior digest,
trainable and total scalar capacities, fit entry attempts, full fit wall time,
downstream head attempts/product bounds, and the cumulative encoder attempt
record. The enclosing candidate clock includes factory/construction failures,
input copying, fitting, cold decode, fresh encoding and evaluation. Failed or
unselected attempts remain in the returned run. Timings are nested and cannot
be added to the enclosing run again. Product counts bound full-shape attempts;
a refusing kernel may have executed fewer terms. The external runner must also
measure total CPU/RSS, original artifact/input preparation and process costs.

## Frozen authored controls

These are numerical software controls, with no external dataset or consumed
final access. Input is exactly `x = [-1, 0, 1]`, one action target `abs(x)`, and
zero value target. The actual upstream artifact has one action weight 1 and zero
value/uncertainty. The base driver returns the actual scalar input.

Lambda is 1. The two predeclared price boundaries are 0 and 1. The independent
normal equations give direct `(x,bias) = (0,1/2)` and linked
`(x,ReLU(x),bias) = (-2,6,7)/17`. Their continuous objectives are 1 and 14/17
before edge cost. The original integer predictions and rounded Q24 parameters
are checked against the corresponding exact discrete objective. `N*C_edge=21`.
Price 0 selects the link; price 1 selects Direct. These chosen boundary controls
are not evidence of a natural-task winning edge or a useful compute price.

A truly zero upstream output produces an exact objective tie and removes the
unused edge. Missing upstream content and refused fits retain complete attempts
without selecting a successful half-run. The original 257-row refusal and a
lambda mismatch are checked before constructing any base owner. A cold selected
head executes through the actual selected driver; Direct performs zero upstream
head calls. Each fit is limited to a 512-byte solver payload and 256 planned
solver multiply-adds in this small control.

The authored task has 4 versus 6 trainable downstream scalars, 6 versus 9 total
downstream scalars, and 6 additional frozen upstream scalars for the link. It
therefore does not establish a capacity-matched advantage. A future scientific
epoch must freeze fresh data, prices, acceptance gates, total cost and strong
flat/ensemble alternatives with fair capacity. A 64-dimensional base cannot
append channels without an explicitly declared column allocation.
