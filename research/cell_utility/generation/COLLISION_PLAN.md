# Disentangle smoothing, collisions and participant mix

The [first next-byte model](PLAN.md) suffers higher test loss with all
eight owners than owner zero alone. It also assigns substantial extra cost
to end symbols. Use the same byte targets and file-based synthetic owner
split. All panels are exposed. No new holdout and no outputs of individual
sequences, model rows or source fragments.

Remove the user bucket to study order-five unconditional loss. Keep the
unigram formula and smoothing weight 16 for every order, except for the
designated size control. Compare the following registered constructions.

* The previous fixed 8,192-bucket order two and five baseline.
* The same estimator with the interpolation strength multiplied by the
  number of owners for the pooled model, holding first-order strength
  at 16 and scaling orders two and five only.
* Exact suffixes for orders one and two, keeping the old hashed order five.
* Collision-free one, two and five with original interpolation.
* Primary: collision-free one through five, using the same interpolation
  at every step. No parameter choice based on scores.

Index real UTF-8 byte values directly and use a reserved start symbol in
each missing context slot. Count exact transitions with sparse sorted
integer identifiers. Match old order-five loss with independent
reconstruction. Verify changes to sparse maps under addition and deletion.
Record distinct contexts and transitions, deterministic transfer size
under sorted 64-bit identifiers plus 32-bit counts, and the end loss.
Explain the entropy effect of pooling conditional distributions and why
a training bound does not determine held-out performance.

Evaluate all single owners and their pool. Hold deployment weights fixed
when comparing owner mixes, and distinguish observed owner zero from the
mean across all singles. Compare the incremental trajectory with owners
in their original order and reverse order after 1, 2, 4 and 8 owners.
Use whole-dialogue paired comparisons (10,000 resamples per panel,
seeds 24122694/24122695) for the full primary versus full hashed,
full primary versus full exact one-two-five, and full primary versus
mean single-owner primary. Require all six simultaneous lower bounds on
the reduction in loss positive (Bonferroni for six). Also require that
pooled primary improve on owner zero in the subset of exact replies
absent from full training, on each panel. Disclose any negative changes
under individual additions. Keep arithmetic over a defined finite set of
owners separate from open membership or universal scaling claims.
