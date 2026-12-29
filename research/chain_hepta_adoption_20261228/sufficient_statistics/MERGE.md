# Two exchanges for the 144-coordinate DSADS readout

Use Barshan and Altun, [UCI Daily and Sports Activities](https://doi.org/10.24432/C5C59F),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Apply the previously registered F transform, splits, regularizer and window order.
Each participant in training is a distinct person in the public data.
The experiment simulates all four in one process. Data have been observed.

1. Each participant supplies the channel sample count, mean and diagonal
   centered sum of squares. Merge in participant order and return means
   and population standard deviations. Normalize, clip and generate
   features locally under this one shared transform.
2. Return the count of windows, 144 feature means, 19 indicator means,
   upper triangle of the centered feature Gram matrix and full centered
   cross-products with indicators. Use little-endian binary64 except
   little-endian uint64 counts. Record serialized body lengths.
3. Combining blocks of sizes n and m shifts each mean by m/(m+n)
   times the difference of means. Expand each centered product around
   the new mean. Local centered sums vanish, leaving the sum of the
   products plus nm/(n+m) times the outer product of the differences.
   Apply to both moments. Scale by the pooled feature deviations,
   using one below 1e-6. The ridge term 0.01 times the sample count
   gives a unique solution since the standardized Gram is positive
   semidefinite. Fold scaling and intercept into the affine output.

Compare all four held folds with direct training. Require unchanged
classifications for every fold in all 24 left-fold orders of the second
exchange, anchored to the original F predictions. Retain maximum score
difference and linear system residual. Confirm total upload plus
broadcast payload below 3% of original windows and labels, excluding
framing, indexing, final deployment and retries. No timing criterion.

Then remove one participant at a time. First verify exact decision
equivalence against direct fitting on remaining rows using the original
shared transform. Independently compare against full refitting including
recomputed raw moments. Any difference rejects a claim of full refit
equivalence for reuse of cached feature statistics. This diagnostic
never selects candidates. A fixed transform may itself contain data
from the removed participant. No privacy, deletion, new subject gain
or deployment claim follows.

Run python smoke.py for local algebra. Running python merge306.py
fetches the pinned public archive and writes merge306.b64 containing
base64 of zlib-compressed JSON. Check the stage before accepting a run.
