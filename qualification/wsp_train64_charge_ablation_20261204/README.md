# Removing a state shortcut can reduce return

Three preregistered, gradient-free edits to the actual trained fit53 checkpoint
remove or halve the first layer's dependence on accumulated charges. All three
reduce the mean value of the original 64 TRAIN roots and fail complete-state
retention. The two full removals eliminate the diagnosed charge-only action
inconsistencies. This is a retained negative intervention result: mechanistic
cleanup alone is not evidence of better control.

## Actual scope and results

The baseline is training-final checkpoint
`608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`,
not the later derived Q checkpoint. The independent environment packet is
`776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`.
Each policy is evaluated under this same reference on all 64 original TRAIN
schedules and 29,215 complete states. The target is fixed-deadline endpoint
classification and additive signed terminal reward minus represented future
action fees. It is not a first-hit contract, clipped cumulative-cost NDU,
population guarantee or market-profit estimate.

| Frozen program | Changed neural words | Independent mean root gain | Negative states | Unresolved states | Changed actions |
|---|---:|---:|---:|---:|---:|
| Zero the charges column | 48 | about -0.007773195171 | 1,360 | 46 | 787 |
| Zero it and recenter the bias at the TRAIN state mean | 96 | about -0.010339977562 | 249 | 23 | 342 |
| Halve it and recenter the bias | 96 | about -0.006999989150 | 125 | 17 | 167 |

Exact rational bounds, native outward bounds, every per-world result and all
diagnostic counts are retained. All three upper mean bounds are negative.
There is no post-result selection of a favorable subgroup or replacement arm.

The anchor is the correctly rounded binary64 value of the exact charges mean
over all 29,215 states, with equal state weights: `0.2281260910491186`. This is
an exposed design distribution, not root occupancy. For each hidden neuron's
original charge coefficient w and bias b, the three operations are `(0,b)`,
`(0,RN(b+RN(w*anchor)))`, and
`(RN(w/2),RN(b+RN(RN(w/2)*anchor)))`. Every other neural word and every
non-neural field remains unchanged. There is no gradient, optimizer, new draw,
fresh64/VAL access or owner mutation in this experiment.

Among 3,186 groups equal in complete State except charges, the original
policy has 28 action-inconsistent and 11 terminal-winner-inconsistent groups.
Both full removals make every group's score words identical and reduce both
counts to zero. The half edit leaves 15 action and 7 terminal inconsistencies.
All three nevertheless harm return. Removing dependence on sunk charges is
justified only for the stated additive future-value objective, including its
represented fee-rounding qualification; cumulative costs can remain necessary
state for a clipped NDU objective.

## Actual execution and independent audit

The unmodified qualified Rust reader performs 96 two-world calls, covering
192 candidate-worlds, in 10.809670855 seconds. Its binary SHA is
`136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf`
and implementation identity is
`67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b`.
The pre-execution freeze is
`cd6cf99b8f56f11fe5416a47c391357e27a243c481ba106d438de47512fe2161`;
the full primary result is
`c42abc6458900aa773cfaa43ba687c06963dc38018f2aff3ed37a3772ef84b49`.

A separately implemented standard-library/Fraction checker passes 5,068,137
checks in 19.742695525 seconds. It reconstructs the anchor, actual binary64
parameter edits, all protected fields, score argmax with the native tie rule,
complete reference graph, coupled policy-value differences and charge-only
groups. It imports no producer implementation and executes no model or
optimizer. It validates actual native scores and their consequences; it does
not independently rerun the full encoder. All 456 pinned inputs remain equal.
Its result is
`ab3cdf70fc25dd41fc39637d2075829c5ad972a3546e944157a38f6e5a8acd3a`.
See `independent/REVIEW.md` for its exact containment convention and limits.

The historical unknown launch of one read-only metadata retrieval is retained
in the independent records. The missing job directory was not treated as proof
that it never ran, and the request was not resubmitted. Version-pinned file
reads recovered the existing evidence without repeating the experiment.

## Reproduction package

`reproduction_inputs.tar.xz` contains the actual baseline, environment packet,
all 64 original public schedules, the three byte-identical frozen candidate
files, and the pinned original Rust reader source. Candidate reconstruction
during packaging is a deterministic byte check against the pre-existing
freeze, not a new proposal or model evaluation. All source files named by the
original compiled-source manifest are checked before packaging.

`primary/` contains the pre-execution protocol, actual experiment source,
complete freeze/result and execution receipts. `independent/` contains the
separate checker, graph algebra, plan, result and transport records. Large
native request/response streams remain under their hash-pinned paths on ROG;
the full result and audit plans identify them. They are intentionally not
claimed to be embedded in this compact package.

Run `python3 verify_bundle.py` for portable file, source and candidate-word
verification and exact stored-result arithmetic. This command runs no model
and does not reexecute the full 29,215-state graph audit. With the retained
streams available at their pinned paths, `independent/check.py` provides that
full audit. Rebuilding the original reader permits a new explicitly labelled
reproduction; it does not replace the retained historical execution.

These failures motivate a separately frozen safe-action Q compiler. They do
not weaken the retention gate or justify adopting the least-negative edit.
No live model pointer, trading service or order is changed.
