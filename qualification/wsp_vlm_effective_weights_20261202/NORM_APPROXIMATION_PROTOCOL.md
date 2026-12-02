# Independent follow-up to actual published VLM weights

The completed original audit is immutable: source 7bb62e221e30d00e908bc0e9587175fddf4147c9, result SHA-256 3db61fa856770db62c78541bf77e44fc126f6c86344ffb4e8bc6252a6fee221e, 17 released archives, 15 edited tensor versions, five actual baseline tensors. It used zero model forwards and zero optimizer steps.

This new analysis responds to two observed issues without changing any original artifact: all fifteen six-decimal historical norm fields differ from exact dyadic norms; dense effective edit minors have rank at least 64. Neither observation alone demonstrates a capability gain, flawed results, or poor low-rank approximation.

## Fixed computations

1. Rebind the original result, original archive inventories, every used archive and all five actual base tensors to their complete SHA-256 digests.
2. Decode BF16 independently through IEEE F32 words rather than the original integer exponent buckets. Recompute base, candidate and difference squared norms with F64 sums. Require relative disagreement with the exact rational values below 2e-13.
3. For 257 predetermined positions of each tensor, independently decode with struct, calculate the exact Fraction difference squares, and compare math.fsum.
4. Construct an explicit rank-one approximation for both the published F32 increment and effective BF16 increment. Start from the column with largest squared norm, with the first index breaking ties. Perform exactly eight alternating matrix products, normalize each direction, and save the final F64 left/right vectors. Compute the full residual directly. This is a diagnostic of an explicit approximation, not a claim that it is the optimal SVD approximation or a rigorous numerical approximation-error lower bound.
5. Preserve all original historical norm values. The original Torch version, instruction set and reduction order have not been reproduced in this scope. A six-decimal mismatch is not, by itself, an invalid checksum or an invalid edit.
6. Recheck captured source and all immutable inputs after the analysis.

No network requests, model loads, neural forward passes, gradients, iterative weight fitting, optimizer steps, checkpoint modifications or private evaluation examples are involved. The matrix products analyze already published parameter arrays; no candidate is submitted.

The fixed cap is 180 CPU seconds, 240 cooperative wall seconds, one BLAS thread and 2 GiB memory, with a 300-second outer supervisor. NumPy import, controls, all input reads, arithmetic and final acceptance checks count; final JSON serialization is recorded separately in the process closure. Deterministic rank-one and diagonal controls address the only new approximation routine. No historical result is overwritten and an UNKNOWN request is not duplicated. One original request identity binds the entire analysis.
