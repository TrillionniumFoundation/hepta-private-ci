# Fixed dispatch on the other two observed panels

Use the same S,V,W percentages (72,18,10), algorithms, decision comparisons,
time boundaries and all-six-permutation design as DISPATCH.md on the subjects
and folds of TRANSFER.md. Use Python Random seed 202612290270 plus 100 times
the fold count plus the zero-based test fold. Alternate timing order reversal
by fold. Report the original fixed split without reselection. Check complete
subject and activity thresholds separately. Enumerate all within-repeat
timing sums across folds and retain both dispatch outcomes even if a
threshold fails. Neither the first HARTH decision nor the reported fixed
mixture probabilities change. This is a realization on observed outcomes.

The artifact is Base64 of a zlib-compressed JSON file.

Public source attribution: Daily and Sports Activities by Barshan and
Altun, UCI 10.24432/C5C59F, and MHEALTH Dataset by Banos et al.,
UCI 10.24432/C5TW22. Both used under CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Changes include selected
channels and windows, scaling, derived features, fitting and aggregate counts.
