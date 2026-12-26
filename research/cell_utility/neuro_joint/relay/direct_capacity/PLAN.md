# Select a topology from previous measurements with shared endpoint capacity

Use the same 12 recorded public streams, eight fixed roots and four
waves. Use only two [established layouts](../direct_tree/PLAN.md),
the direct star and the sorted tree with shorter summary and reply
aggregation. No change of examples, prediction, guard or model. Bind
code and previous lengths before archive measurement.

## Time model

Within each synchronized level, assume independent links at rate R
and a per-endpoint capacity k R shared across all concurrent transfers
at that endpoint. Price the level as L plus 8/R times the maximum
of the largest edge length and largest incident sum divided by k.
Retain all stages including acknowledgments. Give the continuous
switching threshold in the units of delay cost b = LR/8 bytes.
Evaluate k in 1, 2, 3, 4, 7 and b in 0, 32, 128, 512, 2048, with
k=1 and b=128 primary. Include the limits on applying this fluid
transfer model. No production throughput, RTT or pipelining claims.

## Information available to the policy

Start with the star. After each of waves 1 through 3, select the next
wave's cheaper layout under the current measured lengths and known
capacity model. Ties go to the star. Never use next-wave examples
or prices. A two-byte topology token fits in the existing matched
permutation field and is echoed by all seven links. Check byte
conservation including transitions. Use only current observations
available at the root.

* On a star, the root has all seven bit-packed summaries and 27-byte
  projected replies. Construct and price the grouped packets locally.
* On a tree, the root has its three incoming group sizes and the
  individual owner lengths parsed from the summaries. This suffices
  to reconstruct seven star sizes, four leaf sizes and known reply
  lengths. Do not provide the policy hidden raw leaf packets.
* A second implementation uses public interval bounds on each group
  size to avoid the counterfactual compression work where the choice
  is already provable. Require identical decisions and report rates
  of both types of shortcut and full evaluation.

Compare the active observation reconstruction to the recorded complete
ledgers after each decision. Include malformed views and boundary ties.
Derive the variation bound on regret to the wave-by-wave oracle and
test it on all trajectories. Compare against both fixed layouts,
including no-notice costs, and report adverse decisions and first
budget misses. Keep oracle, counterfactual estimates and causal loaded
costs distinct.

## Timing the selection

Measure host wall and process CPU for choosing the next topology, with
identical views supplied separately and common view formation reported.
Time the primary scenario and k=7, b=0 and k=1, b=512. Alternate order
with one warmup and three measured trials for each nonterminal event.
Include the cost of building hypothetical packets at the star. Add
measured extra decision latency to the modeled trajectory at R=10
Mbit/s, reporting it separately from the network term. Rebuild and
repeat independently, requiring machine-independent decisions and
non-clock totals to agree. No new native cluster or real external
measurement is implied.
