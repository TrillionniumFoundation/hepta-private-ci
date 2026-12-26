# Cross-writer transfer and selectively observed outcomes

Freeze before loading the numerical contents of optdigits.tra. Only file
integrity, lengths, corpus documentation and the earlier 1,797-image
development experiment were available when choosing the design. This is a
public reverse-direction study, not the official UCI benchmark direction.
The original training file (30 writers, 3,823 examples) is the new destination
and the original test cohort (13 different writers, scikit-learn digits) is
the development source. Use the corpus and ordered labels without publishing
the raw images. Attribute E. Alpaydin and C. Kaynak, UCI Optical Recognition
of Handwritten Digits, https://doi.org/10.24432/C50P49. The file SHA-256 is
e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd.

## Frozen primary

Use VIEW_PROTOCOL, price 7, no more selection on the source. Refit the two
observed winning policies there (ordinary vote threshold for each view,
expanded pooled empirical table, 500 observations per view, same 800
exemplars). Compare fixed policies on all 3,823 target images in four views.
Also record stop and buy. Before outcome access, finish every target policy
and decision, including the following separate stream. Primary ordinary
minus pooled paid loss. Average the four differences per image, report
positive, negative and zero counts, and descriptive paired mean +/- 1.96 SE.
Require a positive lower endpoint and all four view means nonnegative for
a recommendation. No writer identifiers and no claim of iid writers.

## Secondary closed-loop diagnostic

A single seeded permutation (NumPy default_rng, 134215) of 3,823 is followed
by independent uniform view indices and independent 0/1 probe coins for all
images, in that order. The first 3,072 are split in order into two epochs,
each 1,024 for training then 512 for a decision. Use the original vote rule as
the logging policy with probability-one purchase where it buys and 1/2
elsewhere. Request the other half at most once per id, count all purchases
and compute full classifications only for logged requests. Observe true
labels after choices. Preserve a common log, including price, propensity
and hidden-pixel cost. Treat current-view votes and probabilities as free
given the 32-pixel input. Do not impute feedback into a private scorer.

An update uses the original 500 training images in each view plus cumulative
training blocks, never the 512-example decision blocks. Fit new gain tables
by (view, top vote) and across views. Use the inverse-propensity response
A*gain/p including zero for nonpurchases, then shrink the per-view estimate
toward the other three views with weight 16. Use the native integer update
with scale 16384. Evaluate both automatic per-view and automatic hierarchical
updates. A third policy starts with the vote rule. It compares the current
hierarchical candidate with its retained incumbent using only the next 512
events, then replaces it when the paired estimated net saving exceeds
1.645 standard errors. Ties keep the incumbent. This is a heuristic choice,
not a sequential confidence guarantee. Use the actual observation price for
all purchase decisions. No synthetic null may stand in for a measured update.

Freeze all policies for the remaining 751 examples, then evaluate all four
views using the same payment and report per-image comparisons against the
ordinary rule. Report the experimenter's full counterfactual scoring costs
separately. Learned and fixed policies have different acquisition histories.
Count the collection bill and compute the number of future exposures required
to amortize it under stationary point estimates if the saving is positive.
A parameter update, a common logging experiment, or a gated hold is not
recursive improvement of an improver.
