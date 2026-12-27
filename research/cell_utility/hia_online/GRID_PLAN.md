# Exact integer update for coupled counts

The previously measured paired-bit fit has 35 nonoptimal rounded outputs in
128 two-coordinate columns. Derive a constant-size correction, using only the
public counts and no held labels. Prove it for the bivariate binary-feature
case with ridge on both coordinates. Implement it in native HIA as a separate
profile. Use deterministic ties preferring the old rounded output if it is
already optimal. Do not change the previous kernel.

Check all former valid and refusal cases under the new header, exhaustive
small counts against a wider neighbourhood, maximum counts, and the same
seven covered source pools plus four full refits after removal. Compare the
sum of exact squared error improvements, label flips on the two exposed
assistant-visible panels and native time. A better objective is not evidence
of improved prediction. The feature-wise model is not an acceptable substitute
for the joint baseline when its decisions collapse to one class.
