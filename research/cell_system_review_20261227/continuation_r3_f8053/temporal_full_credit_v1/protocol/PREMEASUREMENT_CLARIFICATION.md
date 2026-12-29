# Premeasurement clarification — original freeze retained

This addendum precedes every native model/gradient execution and every finite-difference measurement in full_credit_v1. It leaves all original frozen bytes, thresholds, input data, selected coordinates and directions unchanged.

## Residual constant

The shorthand a=2^(-1/2) in REVERSE_DERIVATION_V1.md means the exact real value of the already frozen source binary64 constant `2**(-.5)`, not an independently substituted mathematical square root. That binary64 value is 6369051672525773/9007199254740992 (approximately 0.7071067811865476). The continuous model uses this exact value; the native constant is its already specified nearest-even Q40 quantization. No original normalization or scalar constant is replaced.

## Head slice hidden cotangent and refusal witness

The selected native head slice computes all seven head weight/bias gradients AND the internal hidden cotangent DY=sum W_head^T*error. The latter is explicitly implemented in full_affine_backward/full_heads and guarded while it is accumulated. It is not published as a feature or initial-state adjoint; those output fields and non-head parameter gradient fields stay exactly zero in this declared slice.

Consequently the preregistered one-event witness, whose final hidden cotangent would be 8428>4096, must return status 3 with unchanged output for BOTH event_head_credit and event_full_credit. Accumulation can refuse on an earlier head group as soon as the stored DY limit is exceeded. This expectation is justified by the actual chosen slice implementation. A future head-only implementation omitting the hidden cotangent would need its own profile and witness expectation.

The reported head-slice cost includes this transposed readout computation and the DY scratch vector; it is not claimed to measure only head outer products. The full contract's work-byte count already includes DY.
