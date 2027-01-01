# Crossed follow-up on the already evaluated HARTH participants

This follow-up was designed after seeing the two-fold comparison. It cannot
provide fresh confirmation or change the original decision. Reuse the same
pinned archive, window eligibility, people, preprocessing, labels and assignments.
Credit: Logacjov et al., HARTH, UCI 10.24432/C5NC90, CC BY 4.0,
https://creativecommons.org/licenses/by/4.0/. Changes comprise window formation,
derived channels and features, grouped counts and model training.

The 2-by-3 table crosses the two representations with three readouts.

| input | ordinary linear | prototype kernel | weighted linear |
|---|---|---|---|
| spectral 144 | S | K | V |
| signal 234 | L | N | W |

The original S, L, N predictions must match fold by fold. K changes only
the features of the same kernel recipe. For V and W each training window
has weight proportional to the inverse square root of its training class
count. Normalize weights to sum one and apply them to feature moments, target
centering and squared error. Keep the same ridge coefficient. No test statistics
enter fitting. Report all arms including low-frequency labels, not just the winner.
The comparison explores whether the change from spectral to signal features
depends on readout type and whether reweighting restores class recall.
Each fold uses three rotations of the six-arm order. Durations only compare
this test environment. Bin keys are bit masks in SLNKVW order, low bit first.
