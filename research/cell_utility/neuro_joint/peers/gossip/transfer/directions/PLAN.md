# Can deterministic directions preserve useful mixtures without random planes?

Follow the exposed [conditional prior panel](../support/README.md) with
the same public simulations, 48 endpoints, 92 fit tasks, 93 validation
tasks and 93 score tasks. No new independent data. Keep the native
32-slot priors, fine local models and local ridge 1/256 objective. Do
not use targets, validation moments, source names, domain, trial or score
inputs to choose a direction, cluster, rule or topology. Freeze all
parameters before scoring.

## Deterministic streaming reduction

Every leaf contributes a unit-weight uint8 prior. On the public binary
tree concatenate local and child weighted centroids. Forward at most 16
centroids with counts. Where compression is needed merge to exactly
16 groups with the following rules.

* Primary. Start with one group. Repeatedly choose the group and fixed
  coordinate axis maximizing count times weighted sum of squares minus
  squared weighted sum, using only the public 16 retained coordinates.
  Split at the weighted mean. Break ties by group then axis. For identical
  projections split the first largest remaining group in half by list order.
* Substitute a fixed order-16 Sylvester Hadamard basis and the same rule.
* Ward control. Repeatedly merge the pair with least weighted increase
  in within-group squared deviation on the same coordinates.
* At equal bytes, randomize membership by shuffling the incoming list at
  each overloaded node and allocating cyclically across groups. Use 32
  fixed seeds 2412354 through 2412385 on the canonical tree. Never select
  the best seed.

Round outgoing means to uint8. At the root send the 16 final means at
six bits with counts and a four-bit final group map per incoming child
centroid, propagated by local composition of maps. Each receiver removes
its contribution and uses the existing lambda/m nonnegative mixture.
Prove the wire cost under witnessed support and full-width fallback,
bound rounding error, audit membership and quantify the validation
restriction versus unrounded means for the same final partition.

## Simpler protocols and sensitivity

Also aggregate per-slot fit action totals and tool-call counts, without
validation moments, over the same tree. Reconstruct the row-weighted
global hierarchical prior, check against direct pooled fitting and use
it as a local fine-count prior. Compare to removing the receiver's counts
and fitting one scalar toward the pooled peers with penalty lambda/47.
Charge both directions and discuss the different information disclosed
by counts, prior centroids and centralized controls.

Measure canonical serial packets, actual 48-process POSIX pipe delivery
for at least the primary, random and pooled protocols, fallback and
fixture I/O. Replay all 48 cyclic position shifts for each deterministic
rule without averaging forecasts. Study deployment variation, including
the fraction of shifts passing all domains. Treat shifts as sensitivity
checks, never extra tasks. Keep all failures and the previous direct full,
local, mean random and central controls. Report per-domain task Brier,
hit and paired whole-task 95% intervals, 4,000 draws and seed 2412267.

Primary descriptive pass requires Brier increase at most 0.001 and hit
loss at most 0.005 versus direct full in each domain both at canonical
positions and for mean loss over all rotations, and no more than 14,850
peer bytes per primary deployment. No unseen-user or privacy claim.
