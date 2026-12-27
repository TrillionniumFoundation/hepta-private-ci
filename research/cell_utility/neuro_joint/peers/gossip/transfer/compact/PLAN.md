# One tree pass per snapshot on structurally reachable slots

This is a follow-up on the exposed [48-endpoint split](../scaling/README.md).
Use only the same three pinned public simulations, the same task splits,
causal assistant features, fit and validation procedure, tie rule and test
metrics. Freeze models, packets and decisions before projecting test rows.
No new independent cohort.

## Communication and controls

The prefix generator implies that among the 64 bins, only 32 can occur.
Parallel calls imply a nonempty previous action. A previously seen action
also implies a nonempty previous action. When the last two actions are
equal and nonempty the action must have been seen before. Keep exactly
the compatible slots. Check on all inputs. Test lossless full optimization
against the original 64-slot control.

Use three fixed comparisons of local uint16 prior probabilities at slots
0, 40 and 56 against 1/2 for eight buckets. These represent early user,
early tool and late tool histories without a repeated or parallel last call.
Each client contributes once. A tree reduces counts and integer probability
sums upward, then distributes counts and rounded means downward. Each
receiver removes itself using its local contribution and projects any
out-of-range average back into [0,1]. Use the existing lambda/m objective
with private validation statistics. Primary precision is six bits in both
directions. Also report four, eight and sixteen bits, and sixteen buckets
by adding slot 16 to the six-bit rule. Prove a bound on the extra rounding
error conditional on the fixed partition.

Compare to all of the following.

* Solo, local calibration and local refit with no traffic.
* All-to-all direct uint16 prior delivery, receivers optimize locally.
* A trusted central full solve receiving reachable priors and masked nonzero
  validation moments, returning a uint16 prior. Include a tighter version
  using uint8 priors and float16 moments with uint8 delivery.
* A central star computing the same six-bit public buckets without receiving
  validation moments. Check identical decisions to the tree.
* The previous 16-cluster uint16 tree with all 64 slots and fresh reductions.

For each communication protocol include both directions with all binary
headers, never count a receiver copy twice. Use actual 48-process POSIX
pipes for the primary tree and full serialization for remaining comparisons.
Report fixture overhead separately. Compare visibility and assumptions.
Neither compression nor a missing source field proves privacy.

## Repeated and changing snapshots

From each of the 12 domain/shard groups reserve the final sorted fit task
across its four trials. Keep validation fixed. Send four complete versions
with 80 unique fit tasks, the same 80, 81 after adding the first group's
reserved task, then all 92 after adding the other eleven. The final version
must reproduce the earlier 48-endpoint panel. Count changed slots, check
that incremental decoding reproduces cold delivery, charge even unchanged
links for their version frame, reject skipped and replayed versions.
Contrast fresh frames with the shorter of fresh or changed-field encoding.
Report the previous adaptive tree with its unmodified restart semantics.

Primary descriptive gate at the final version requires Brier increase at
most 0.001 and hit loss at most 0.005 versus direct full in each domain,
and strictly fewer cold bytes than the new masked uint16 central control
and the prior 16-cluster tree. Report every failure separately, including
against the lower-precision center. Pair by whole task with 4,000 draws
and seed 2412267, averaging across shards and trials within each task.
No claim of equivalence in a population or of private user training.
