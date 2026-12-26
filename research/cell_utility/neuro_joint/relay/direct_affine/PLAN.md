# Can a two-parameter correction fit the exact same 539-byte allowance?

Use only the [exposed fixed support panels](../direct_few/PLAN.md), same
task/teacher order and visible projection, held middle 50, first and last
8/16/32, one teacher at a time. Reproduce frozen and full precision
baseline scores. No new blind inference. The two teachers reuse the same
114 task identities, have possible access to resolution steps and the
source models retain their airline/retail labels, even when reloaded.
Treat the 12 paths as paired alternatives and preserve duplicate weights.
Their predicted probabilities are never averaged.

## Packet and certificate

Each nonroot sends four task-weighted means per owner in a single
8-byte body. The means are y, p, p² and py for clipped source probability
p and true support label y. Use exact rational statistics of binary64
model outputs, normalized by task, nearest-even at integer scale 65535.
Owner zero keeps exact local terms. Multiply intervals by task counts
before averaging and intersect each with [0,1]. Choose b,s from the
same constrained affine least squares rule as before, using the
decoded center. Round both to binary32 before making a decision.
Before installation, bound the untruncated support risk difference
relative to the **exact** global task mean, then apply a conservative
guard for binary64 computation and output clipping. Accept only a
strict negative upper bound. Otherwise send slope zero with binary32
estimated prevalence and bound the residual risk overhead. Charge
one 8-byte model reply and the usual receipt per remote either way.
Check on every fit that the realized task loss for actual clipped
predictions honors the certificate, including rejected proposals.

## Controls and measurement

Recompute the 539-byte task mean and scalar shift, the original 763-byte
affine, and each cold plain solve. Compare the compressed correction to
the independent **local** task prevalence at each owner using only its
support subset, and to a local uncompressed affine using the resident
source model. Assign each middle query task to owner j modulo eight
using the middle subset's zero-based sorted index, identically across
orders. Score task-equal Brier and strict .5 hits. Compare the new method
to shared task mean, local task mean and full affine. Give pairwise
wins, losses and task-level 20,000 resample intervals (seed 24123123,
tail .025/36). Success needs strictly negative upper bounds against
both constant controls in every panel, and at most 1e-4 excess Brier
against full affine in every panel including the adjusted upper bound.
Also report full ridge contrasts and failure cases. Retain direction,
teacher, training-source and budget strata.

Charge the version pre-load separately. Include per-path CPU and wall
for support preparation, fit plus transmission, verification, evaluation
and timing of controls. Compare bytes and CPU per Brier improvement,
including a bandwidth break-even of full versus compressed calibration
under a serial CPU plus bytes/rate proxy when defined. Report actual
paired slowdowns. Include source reconstruction and projection time.
Freeze the code before replay. Require identical independent non-clock
records. A proof refers to support risk. No externally redeemed work,
network timing or unobserved-task guarantees.
