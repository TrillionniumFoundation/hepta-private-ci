# Scoring layout experiment

Freeze the same windows, training, S/V/W, 72/18/10 selection and seeds as
DISPATCH.md and PAIR.md. Compare S (original baseline), D (original dispatch),
F (optimized baseline), R (optimized dispatch). Match SHA-256 of the actual
normalized test rows, choices and predictions on all 11 folds to the earlier runs.
The candidate is accepted as numerically equivalent on a fold only if every
class agrees on every pass. Report feature and score maximum absolute difference,
minimum top-two gap and how many gaps exceed twice their own score error.

Both optimized paths use contiguous time series, blocks of 128, a shared
covariance diagonal, batched spectral bands and dot reductions. Include layout
conversion, indexing, decision and routing in scoring times. Retain the first
warm pass separately. Run two four-order blocks with equal positions and use
the sum of per-fold medians. No training time in this comparison. Report R/D,
F/S and especially R/F. Require correct decisions per second to improve against
the optimized S on every task before claiming a gain under matched engineering.
Do not use these observed panels as new blind tests.

Data transformed from HARTH (Logacjov et al., UCI 10.24432/C5NC90),
Daily and Sports Activities (Barshan and Altun, UCI 10.24432/C5C59F), and
MHEALTH (Banos et al., UCI 10.24432/C5TW22) under CC BY 4.0,
https://creativecommons.org/licenses/by/4.0/. Only aggregates are exported.
