# 108-column layout, linear fit and folded affine export

Hypothesis: removing extrema, first differences and lag products avoids work that a
single compact readout may not require. Keep the same held windows and per-fold
training sets as DISPATCH.md and PAIR.md, including their public UCI attribution
and CC BY 4.0 license. These panels were observed. Do not treat them as blind.

F is the optimized 144-column baseline. C drops those four channel blocks.
Q also replaces the spectrum and RMS with log values after adding 0.0001,
and covariance with correlation clipped only in the denominator by the
same floor on each RMS. H adds the inverse square root frequency weights.
Primary candidate Q. C and H are diagnostics. Same ridge constant 0.01.
All models fold centering and scaling into the last matrix and bias.
Check the original F decisions against the previous S. Count all changed
decisions after folding and test the margin per window. Time feature generation,
the matrix, finite check and decision after a full warm pass with eight
balanced orders. Report fit and weight bytes separately.

On each panel require higher equal-person mean, nondecreasing minimum person
and class recall and no loss over 5 percentage points for any of those groups.
Also require more correct decisions per scoring second than F. Do not retune
or select by fold or by observed labels. Report all arms whether gates pass or fail.
