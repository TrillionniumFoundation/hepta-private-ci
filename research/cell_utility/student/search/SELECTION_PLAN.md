# What is identifiable from order matches?

[Current teacher handoffs](README.md) have excess selections. Retain
the split, archive and host scope, prefix information and weights.
Use all reads here to isolate the selection failure and maintain
the same exhaustive controls. No action other than the simulated
read. No manual keyword expansion, inspection of text or new inputs.

First derive the finite-sample best exact match available to an
arbitrary equivariant deterministic selector acting on the **multiset**
of current 26-entry local vectors. Within a tie all identical items
must receive the same decision. Cross-trial collisions also matter.
Compute this ex post bound with both trial and account weights. Give
the corresponding sharp expected bound for an invariant distribution
over sets with random tie breaking, and separate within-trial harm from
cross-trial harm. Compare more detailed versions with the raw six
observable fields, not order handles. Include toy exact enumeration.
These are diagnostics, never used to pick decisions.

Second use a new rank-based set policy. Choose k in 1..roster size
using only the training traces. Perform account-exclusive out-of-fold
training on both teachers to obtain membership scores unaffected by
the account. For each eligible k, fit a score for matching **the exact
set** by taking k highest members, using expected match over ties as
a fractional training label. Features include k, number of visible
mentions, roster size, current text flags, ranked score gaps, levels,
raw hits and their sums. Ridge 4. At inference use the previously
frozen combined membership model, largest fitted exact-set score then
smallest k, ties in members resolved by existing roster order. Compare
to threshold .5, fixed top one, training cardinality prior, a learned
cardinality predictor with same features, explicit mention and status
plus text. Freeze code and training profile before result evaluation.

Primary requirement in each panel: outperform both the prior exhaustive
head and the exhaustive text rule in account-weighted exact set accuracy.
Control six comparisons by Bonferroni, 10,000 paired account resamples,
shared seed 24122730. Also require pooled selection precision improvement
on each panel vs previous exhaustive head. Track order changes, recall
and excess under changed order. Cover the same simulated accounts and
first-utterance diagnostic. No additional independent evidence claimed.
