# Why does the first feedback actor lose?

After [the first reduced trial](pooled-effects.json), keep the identical public
measurements, draws, dimensions, three seeds, 512 updates and both objectives.
This remains an exploratory study on the tuning group. In particular, there
is no claim of independent replication when training and evaluation data are
reused. Keep the full-dimensional test sealed.

1. Change one anchor. At every date predict future average energy as a residual
   from the training mean, not the latest input. Keep all energy observations
   available to the network. Retrain matched open schedules and feedback. The
   baseline schedules with a new anchor are the comparator for all methods.
2. With the new anchor, try two limits on the adaptive deviation of allocation
   logits. Each deviation is lambda times tanh of the actor output. Set lambda
   to .25 or .75. Keep a fifth cash coordinate in all cases.
3. Also use each limit after a common 256-update schedule-only warmup. Check
   the parameter digests at that boundary, not just equality of random seeds.
   No selection across limits or seeds. Credit the warmup with 256 of the
   512 updates. Retain all 72 fits.
4. After training, switch off the feedback term **within each fitted model**
   and reprice the rounded decisions. Keep its learned content, encoder and
   schedule. This paired intervention isolates the use of feedback at inference.
   Compare separately with a network trained without feedback. Record whole
   suffix log loss, all four physical or language errors, both certainty
   equivalents and mean return. Use the same scalar reference risk law.
5. For every limited actor, verify the maximum action probability deviation in
   total variation, a pathwise bound on the cumulative portfolio including
   cash, Q24 feasibility and invariance to hidden prefixes. The bound concerns
   two policies sharing the same offers and base schedule. It cannot bound
   the difference between independently trained networks. Supply the proof
   for holdings and for the vintage-sensitive delivered content.
