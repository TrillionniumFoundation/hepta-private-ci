# Frozen public checkpoint comparison: execution notes

This is a three-source reproducibility study of the released numerical methods at
`FabSchmeiss/FromDiagnosisToRepair@76a4b00513e4d1abb55794efd6617ce3dbd22168`.
It does not launch an editor or reconstruct an unavailable author conversation.

The source set is the first published seed (1001) for MNIST Seven, Fashion-MNIST
Ankle boot and Fashion-MNIST Pullover US1. The selection rule was written before
any local source-model inference and is not based on archived per-case results.
The paper's aggregate results were read. This exposure prevents a claim of blind
method discovery or a new nine-checkpoint result.

The eight families each use at most ten validation evaluations including the
source. Shared candidate states are physically evaluated once; each family has
its own predeclared menu and the original acceptance/ranking rule. Both Adam
trajectories run all 1,000 epochs and four batches per epoch, independently of
validation. Across three sources this is 24,000 actual source-parameter updates.
The synthetic qualification checks cross-entropy gradients and optimizer defaults
without an optimizer step.

The exact released AST bodies of MLP32, numerical methods, baseline checks and
ranking are compiled with the real numerical libraries. Unrelated CLI imports
are omitted. This is an explicit portable entry point, not the author's complete
historical environment. The released numerical `methods.py` SHA-256 equals its
historical manifest. Several surrounding released files have different hashes
from historical private-file hashes. The pinned public bytes are authoritative
for this run; the private historical versions are not claimed as recovered.

Images are fetched from official distributors and must match the author's raw
SHA-256 values. Raw image arrays are decompressed in memory, which keeps each
artifact below the formal worker's per-file limit. Repair and validation indices
are the public author indices. Test bytes are fetched only after all 24 choices,
their actual serialized states and their hashes have been sealed. No images are
written to or included in artifacts.

Every epoch has a durable before/after progress receipt. An interrupted epoch
keeps an interval of zero to four possible unrecorded updates; it is not retried.
Each capped candidate is retained, including inadmissible candidates and QP
failures. Source retention is explicit when no candidate passes. Native full
model inference and cached-feature inference use matching batches for equality
checks; selected validation decisions are also checked against the original
whole-cache scoring shape.

The QP uses analytical objective gradients and is a constrained numerical solve,
not neural-network backpropagation. Successful SLSQP termination and primal
tolerances are required, followed by actual float32 prediction checks. This is
not an exact optimality proof. Ridge and pseudoinverse are direct algebraic
updates. Adam is the gradient-training comparator.

The paper's retention gate permits up to two percentage points of recall loss
per class. It does not protect every previously correct example. Paired gained
and lost predictions are therefore reported separately. These classifier gates
do not replace Pocket4's prior stricter contracts or authorize production edits.

The effective child bounds are one CPU affinity, 8 GiB address space, 500/550 CPU
seconds and a 540-second alarm inside the formal 600-second task. Original
baseline arithmetic temporarily requests two Torch threads on that same one CPU;
the entry records this and restores one thread before Adam. Actual package
versions and independent numerical qualification are persisted before fitting.
No package installation or environment mutation is performed by this entry.

Invoke once in a fresh scientific child process:

```bash
PYTHONDONTWRITEBYTECODE=1 python run_frozen.py --output /tmp/diagnosis-output-unique
```

The output directory must not already exist. On any error, collect the progress,
partial candidates and completion record before considering a separately frozen
execution revision. Exit zero alone is not the science completion condition.
