# Can catalogue transfer be compiled into native cells?

Use the already frozen [service model](../FROZEN.md) and binary gate.
This benchmark is downstream of the development evaluation and has no
claim to another holdout. It cannot rescue generalization if accuracy
is inadequate. No issuance, action invocation, network or raw text.
The Hepta CellHeadV1 and SharedEncoderOwnerV1 permit inputs up to 4096
coordinates but at most 16 actions per cell head. The existing 64-feature
replay harness is narrower. Do not change the underlying model contract.

Fold the training head, train-to-dev similarity matrix and history cosine
term into a 1025 by 30 readout, one final bias coordinate per action.
Round once into Q24. Use two native cells of widths 16 and 14 with one
shared encoded prefix, alongside the fixed binary gate in a separate
320-feature pass. Compare the unfused 53 original logits plus the 30
history scores under the same input quantization, composed at the host.
Both should use the real Hepta library. Include a dense all-integer oracle
for every native logit and reconstruct the true floating reference using
the frozen code.

Report error terms for input and weight rounding, integer division and
folding, truncation toward zero, nearest-rival gaps and abstention under
uncertainty. An unguarded pass requires exact agreement of the call decision
and combined winner, including ties, on every observed position. Require
no discrepant *released* decisions for a guard using the analytic gap.
Even a released label is an offline prediction. Verify invalid shape,
excessive coefficient, ordering and unknown schema cases. Compare candidate
counts, coefficients, serialized bytes, native calls, elapsed times and
cut points separately. A faster call need not imply a faster serving system.
