# Independent compact dispatch under group constraints

Use python3 -ISBO bound.py with the aggregate projection in this directory.
Each row lists the panel, group type, index, number of windows, F hits, gains
from H where F is wrong, losses to H where F is correct, and the allowed loss
rate. Here F is the 144-column baseline, H is the weighted 108-column model.
These are the observed panels from COMPACT.md, with the CC BY 4.0 sources
and transformations in DISPATCH.md and PAIR.md.

Fix all predictions. Independently choose H with constant probability p per
window. For a group with g gains, l losses and allowance b windows, it passes
exactly when Binomial(l,p) minus Binomial(g,p) is at most b. The two counts
are independent because no row is both a gain and a loss. Calculate the
binomial weights with integers and compare the sums as fractions. Disjoint
groups are independent. Where groups overlap, both pass events increase
in the same correctness bits. Conditioning on one bit at a time gives the
product lower bound and the smaller marginal is an upper bound.

The expected floors hold up to p=24/145. For p in [37/50000,24/145], select
one baseline-worst subject in each task. They have gains and losses of
(27,14), (175,55), (94,8) and zero tolerated loss. On any interval [a,b],
couple the selections by independent uniforms. Giving all gains rate b and
all losses rate a dominates the actual success event. Multiply the resulting
three probabilities across the independent tasks. On all 115 intervals the
upper bound is below 0.95, at most 0.949946922 rounded up. For p at or above
24/145, grant every gain to sports class 11 and use 24/145 for every loss.
The probability of at most 26 losses out of 147 is at most 0.691519115.

So a 95 percent joint floor target requires p below 0.00074, limiting the
smallest expected subject-mean gain to less than 0.001097 percentage points.
At p=0.00065 the product lower bound exceeds 0.95. This is a bound for
independent selection on the fixed observations. It is neither a statement
about other selectors nor a guarantee on new data. It covers group thresholds
alone, excluding elapsed time and realized task means.
