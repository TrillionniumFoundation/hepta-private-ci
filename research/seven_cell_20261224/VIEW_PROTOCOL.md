# Fixed observation protocol on a public image corpus

Use the 1,797 images returned by scikit-learn load_digits in file order.
SHA-256 of row-major uint8 images followed by uint8 labels is
87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826.
This is a separate development study. Before freezing, only shape, type and
checksum were read. Use [0,800) for labelled nearest-neighbour exemplars,
[800,1100) to fit policies, [1100,1300) for selection, [1300,1797) once
for evaluation. Refit selected rules with [800,1300). Do not tune on the
evaluation block. No digit from an evaluation view is in another split.
Independence of writers is unknown.

One observation initially gives 32 pixels (top half, bottom half, left half,
or even checkerboard). Either predict now or pay for the other 32 pixels.
The same integer squared-distance, seven-neighbour classifier serves each
view and the full image, with ties by exemplar index. The output probability
is the vote count divided by seven. Score half the multiclass Brier loss plus
the observation bill. Work in units of 1/98 for exact integer comparisons.
Use prices 2, 7, 15 and 32 in these units. No access to hidden pixels, true
loss or outcome in a gate. Full predictions will be evaluated for all images
after decisions for counterfactual scoring. Report simulated query volume,
never actual compute savings from this full-information evaluation.

Ordinary controls in order are always stop, always buy, fitted view-specific
constant, maximum-vote threshold, margin threshold and a separate empirical
gain table per (view, maximum vote). Fit thresholds per view, buying below
or at the cutoff, taking fewer queries at ties. All use the same training
labels. Expanded choices add a pooled maximum-vote table and a view-specific
table shrunk towards its other-view estimate with weight 16. Round the latter
to the nearest integer in units of 1/(98*32768), ties toward the prior.
Empty bins use zero gain or the available prior. Require strict predicted net
gain. Use all four views with equal weight. Select one global rule from each
menu on validation per price, first in the menu at ties. Report all rules.
Use the native HIA update as an independent local reproduction of each
table fit, including the selection stage. Also compare the simpler methods
directly. A separate native four-view pipeline is not presumed.

Primary comparison ordinary loss minus expanded loss at price 7. Average
per-image differences across views first, then report mean and descriptive
paired standard error over images. To support expanding the menu here require
a positive lower endpoint of mean +/- 1.96 SE and no view with higher mean
loss. Other prices are diagnostic. Replayed or CPU checks of the same data
are not extra independent trials. The splits are public, not a sealed
external evaluator. Neither a universal optimum nor autonomous RSI follows.
