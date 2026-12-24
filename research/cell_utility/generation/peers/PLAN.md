# Can cooperating byte models specialize from visible queries?

The previous [two-expert gate](../mixer/README.md) mixes suffix orders,
without a strong user signal. Hold the same exposed SGD panels and exact
prefix projection. Group training dialogues into eight cells using
**only the first user message**. No target bytes, labels, service names,
actions, task IDs, splits or rewards in route construction. A cell is a
generator of conditional byte probabilities. No existing service is run
and no private traffic is gathered. Record aggregate scores and costs
only, never messages, centroids, individual routes or transition tables.

## Separation of effects

1. Keep ownership by training file number modulo eight as in earlier
   experiments. Each source contributes counts to whichever cells its
   dialogues select. Freeze a train-only routing vocabulary and eight
   centroids. Unit-normalized unigram and adjacent-bigram TF-IDF from
   the opening question. Document frequencies must be at least 8,
   smooth IDF by 1, no stop list. Spherical hard clustering initialized
   by a uniformly drawn point then squared-distance sampling, 20
   updates, seed 24122700. Lock code before scoring. Empty text gets
   the lowest numbered route. Report cluster size range, routing entropy,
   how many sources supply each route and exact sums of counts after
   merging all cells. A coordinator sees the training vocabulary and
   opening features in this experiment. This is not a privacy mechanism.
2. Reproduce the earlier global half-and-half suffix model G using all
   transitions. Each cell has the identical fixed order mixture estimated
   on its own assigned data. For cell j let the served model be
   E_j = .75 G + .25 local_j at every prefix. The global path is an
   explicit dependency and a compute cost. Keep G itself as another
   expert. Explain why a materialized mixture differs from an average
   of counts. Test a negative control permuting complete training
   assignments among dialogues (same sizes, seed 24122701).
3. The opening gives the closest centroid. Compare fixed G, same-cost
   nearest E, displaced E (index +1 modulo 8), best-two and full
   pools with online weights, and uniform local E at each step.
   The **primary** uses G, nearest E and runner-up E. The prior is
   one half, three eighths and one eighth respectively. For full pooling
   give G one half, the nearest E one quarter and the other seven equal
   shares of the remaining quarter. No reranking on actual outcomes.
   Use Bayes weights after visible completed responses and the observed
   prefix of the current response. Never feed a predicted byte its own
   target. Start fresh at each dialogue. Contrast updating only at
   response boundaries. Repeat the primary on the permuted bank.
4. Prove a per-dialogue log-loss bound against each active expert.
   Verify it numerically and use an explicit sequential reference that
   also checks prefix consistency on short examples. An offline sum of
   likelihoods is permissible as an independent check. Count routed
   cell calls, message bytes under an explicitly stated protocol, and
   direct fit and inference CPU. Do not infer network timings.

## Acceptance

Compare per-dialogue loss of the primary to fixed G, nearest E, displaced
E and the permuted counterpart on both panels. Require positive lower
bounds after Bonferroni adjustment over eight paired comparisons, using
10,000 complete-dialogue resamples per panel, seeds 24122702 and 24122703.
Also require lower loss than G on previously unseen full replies and
lower overall loss than the full online pool plus .005 bits/target on
both panels. Include gains and harms by assigned cluster, exact target
counts, per-dataset overall teacher-forced loss, contribution of first
answers versus later answers, the oracle over fixed experts and all
failures. No task-quality, free-running generation or scaling law claim.
