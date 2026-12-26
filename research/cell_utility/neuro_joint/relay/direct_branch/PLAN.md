# Does a cold one-bit decision beat a paid resident model?

Use exactly the [already exposed](../direct_telecom/EXPOSURE.md)
telecom op panels and [small support sets](../direct_few/PLAN.md).
As before there are 50 evaluation tasks, two teachers, 8/16/32
training tasks taken separately at either end. Keep all unfiltered
predictions and add [the previous exact-history sensitivity](../direct_affine/EXCLUSION.md).
Repeating tasks and paths cannot increase the independent sample size.
No threshold, tree, feature selection or vocabulary training.

## Branches

1. Primary. Did the most recent visible assistant turn call any tool?
   Use the existing last-action flag at input index 2. No earlier action
   gives zero. No current or future action can enter the flag.
2. Is this the first visible user message? Negate the users >= 2 flag
   at index 24.
3. Negative control. A fixed random signed projection of the legacy
   hashed lexical inputs. Use PCG64 seed 24123127 for 256 equiprobable
   signs. A strict positive gives one. This arm sees current visible user
   words. Its map is fixed before scoring and does not fit a vocabulary.
4. Constant branch. All rows in the same class. Check against the
   prior shared prevalence.

For each branch fit two conditional call rates. If a branch is absent,
use global support prevalence for that branch. No smoothing or fitted
threshold. Clip to [0,1]. Return two binary32 probabilities. Each
remote's 8-byte body contains four little-endian 16-bit counts (branch
and label). Run two weighting regimes. First count events exactly.
Then use the event counts per task to estimate four within-task
frequencies, average locally giving equal weight to each task and
round into unit-scale Q16 via nearest even. Root uses original task
counts as aggregation weights, and exact local terms. Charge seven
remote summaries, returns and receipts, expecting 539 bytes. No resident
source model. Compare per-owner local-only estimates, shared prevalence,
compressed calibration, previously funded one-wave training and full
ridge. Explicitly record old-model installation bytes and any use
of the test utterance or words, including data preprocessing.

## Kernel, verification and outcomes

Use an actual compiled HIA v9 kernel to count branch/label pairs and
produce an exact packed 8-byte count field. Check a C and Python
reference, malformed inputs, lane boundary cases and HIA Core on
synthetic inputs. The host handles task weighting, framing and
recipient installation. Time construction, native calls, complete fit,
query and independent verification. Repeat the entire replay from
scratch and verify byte-identical non-clock output.

Score each task equally with strict .5 hits. Compare the task-weighted
last-action arm to the event-weighted version, exact shared task rate
and the resident compressed affine family's mean **loss** across
12 fixed source paths. Pair tasks and resample 20,000 times (seed
24123129), each tail .025/36. Require simultaneous negative upper
bounds on all 36 differences for the primary criterion. Include
unfavorable teachers, sample sizes, exposure and branch support counts,
positive call rates, misses, latency and the zero-communication control.
This is an exploratory test after disclosure. No external traffic.
