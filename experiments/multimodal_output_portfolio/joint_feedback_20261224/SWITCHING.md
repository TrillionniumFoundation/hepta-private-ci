# Reallocate between the neural exchange and its own base at each decision

After the [training comparison](exchange-dev-scores.json), the risk-trained
centered exchange appears useful on average but worsens the image and loses
on one speaker relative to disabling the exchanges. All results on the same
four speakers remain exploratory even if they are used to solve a new
optimization. Keep subjects 26 through 34 for an additional locked protocol.

Take all three risk-trained exchange bodies and all seeds. Keep proposals,
physical prices, external expiry, conditional preferences and daily and
terminal capital margins from [EXCHANGE.md](EXCHANGE.md). Consider three
binary gates, one before each pair of adjacent dates. An enabled gate
allows all three neural pairings on that date. Each of the eight virtual
histories evolves its own orders. The weights choose a physical mixture of
new purchases, **before** losses. This is distinct from random selection.

1. Compare all disabled, all enabled, one common distribution on the eight
   paths, and a causal distribution whose first through third gate may
   condition on the corresponding history of one through three public
   activity bits. Use a common policy across the three seeds within body.
   Minimize the bounded reference loss in each case. The full feasible
   class includes switching at vertices and interior physical mixtures.
   Reprice mean reward and exponential utility as secondary outcomes.
2. Also optimize the causal class with the [1/512 support robustness](SHIELD.md)
   relative to disabling all gates in the same fitted network. Retain all four
   head protections and nominal no-increase of bounded loss on each calibration
   speaker. Keep the incumbent available. A tie or rounded infeasibility cannot
   authorize a change.
3. Compute global supporting lower bounds using a separate dynamic program
   for the minimum cost of a linear gate policy. Retain the continuous result
   and any numerical gap. Compare each Q24 deployment against this bound,
   explicitly allowing for changes in the order polytope caused by rounding.
4. Round causal flow by recursive splitting. Settle physical lots online,
   preserving each row and column exactly. No access to future bits. Bound
   rounding displacement and verify at each date. Run HIA receipts and
   independently reprice. Check all-off and all-on against the original
   live ledger. This study does not alter the saved neural parameter files.
