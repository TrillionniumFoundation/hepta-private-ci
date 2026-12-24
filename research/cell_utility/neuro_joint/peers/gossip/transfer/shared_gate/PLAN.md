# Can shared gate estimates stabilize each receiver under the old byte budget?

Retrospective follow-up to [local cross-fitting](../gates/README.md).
Use only the same three pinned public simulations, fixed fit / validation /
score task split, balanced and concentrated-fit allocations with balanced
validation. Eight new allocation seeds 2412418 to 2412425 and four paired
layouts each. No additional independent tasks. As before, one contribution
per receiver per local validation task. A given task has four archived trials,
seen by different receivers. Those contributions are correlated. Only fit
data determine the original Ward or random groups. The second pass newly
shares summaries of held validation errors. No score inputs or score labels
enter either pass or predictor fitting. Freeze all predictors before projecting
the exposed score panels.

## Two passes on the same 48-node tree

1. Keep the [16-cluster tree](../directions/README.md), original conditional
   support check, eight-bit upload and route maps. Round final downward
   centroids to four bits in place of six. Subtract the receiver's own
   reported eight-bit values, clip, and fit the original local constrained
   readout against its validation moments. Retain full-width fallback.
2. Use the exact local task leave-one-out scheme of the previous study.
   Each receiver produces two task-averaged numbers, the squared disagreement
   A and the improvement G = 2B - A in Brier over local refit. Quantize
   A on 0 to 2047 and G on -1023 to 1023 after scaling, nearest integer.
   Enter these into one of four public buckets, zero elsewhere. Sum on
   the same tree with four pairs of 17-bit integers per upward payload.
   For each bucket the root computes a = clip(1/2 + sum G/(2 sum A),0,1)
   after dequantization, taking 1/2 for a zero denominator. Send all four
   nearest uint8 weights down. Combine the final respective full-validation
   predictions as refit plus a times the peer difference.

Use the same 19-byte header everywhere. With reduced support the predicted
cost is 14,523 - 3,008 + 47(38+17+4) = 14,288 peer bytes. Serialize both
directions, enforce integer and fallback bounds. On the first seed and
canonical layout of each allocation check actual POSIX tree messages and
receipts against replay. The trusted fixture may compute local held moments
outside the processes, and must verify received assignments and table before
feeding moments. Separate fixture from peer cost.

## Buckets, baselines and risks

The primary bucket uses two local bits. The first is whether twice the number
of fit trials is strictly less than the number of validation tasks. The second
is whether the average number of actions per validation trial is at least
16. The latter threshold is motivated by previous exposed action counts. It
can act as a domain proxy. No sender includes a domain, archive or user label.
Report proxy strength descriptively. This proposal deliberately changes
the information boundary. A parent may see a child's bucket, activity and
validation statistics. No privacy claim. Require explicit permission before
any possible application to new data, which is outside this experiment.

Controls use the same 4-bit Ward tables with one global bucket, position-only
random bucketing (seed indexed by assignment and layout), the first bit
alone, and the second alone, charging four fields in every case. Also keep
local refit, pure 4-bit Ward, fixed half, previous local continuous and
loss-weighted gates, and local continuous shrunk halfway toward 1/2.
Run identical two-bit pooling on a random 16-cluster tree at the same price.
Use 6-bit Ward with its local continuous, loss-weighted and fixed half
readouts as original controls. Include unquantized pooled A,G and weights
on both 4-bit and 6-bit centroids as diagnostics, not priced as deployments.

## Decision

Score and pair by the unchanged whole-task procedure. Report equal receivers,
small, large and fit-trial weighted. For the nine primary cells of gates
require at most +0.001 mean Brier and 0.5 percentage points hit loss against
local refit, pure 6-bit Ward and 6-bit half blend, plus a hard 14,523-byte
cap. Record joint deployment sensitivity. Separately require evidence for
organization and sharing relative to refit, random clustering with the same
gate, position-only random buckets and the 4-bit local continuous gate.
Reuse the negative Brier, paired interval, hit and 36-comparison Holm sign
rule of gates, 4,000 draws seeded 2412267. Preserve all failures and report
how much is explained by each single bit and quantization. Even a passed
proxy rule does not imply authentic community discovery or permission
to share validation-derived information.
