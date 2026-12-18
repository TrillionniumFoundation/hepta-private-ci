# Single scalar boundary communication with finite precision

Evaluate the previous stationary dual relay on the historical audio data using the original flat, ten-coordinate Fisher representation. Freeze the prior teacher and replay its hash across all 70 balanced four-versus-four speaker splits. All data have been examined before and the splits reuse the same eight speakers. Treat the findings as descriptive. The training fold alone determines the projector, calibration where applicable, class prototypes, targets, kernel width gamma and ridge coefficients. Hold out labels until after each forward pass. Do not retrain at any bit depth. Record counts, flips relative to the exact Gaussian decision, prediction hash, per-speaker totals and a deterministic certificate of preserved argmax for bounded noise. Do not save individual recordings or identifiers.

One sample passes ten physical scalars, one per prototype, for each boundary variant. With e=exp(−2 gamma) the legal kernel range is [e,1]. Compare the following affine codecs.

- Uncorrected physical boundary with zero-based range [0,B1].
- Original boundary with full relay range [B0,B1].
- Original boundary using the subinterval implied by [e,1].
- Both feedback gains multiplied locally by J/(G q), with q=(b−B0)/(B1−B0), so the legal range becomes [B0+e(B1−B0),B1]. Only the physical scalar reaches the receiver. Require exact finite-code agreement with the following direct kernel control up to floating-point tie issues.
- Exact kernel features scaled on [e,1]. Also test a secondary receiver for the linearized boundary. It reconstructs the ten cosines, applies the prototype pseudoinverse and unit-normalizes before recomputing the kernel. Report conditioning.
- Ten original unit Fisher coordinates on [−1,1]. Re-normalize the received vector and compute the same kernel.
- Ninety-six raw flattened input coordinates with per-column train extrema, clipped on transmission. Recompute the teacher. Report pre-clipping incidence, but do not assign a transport certificate to this control.

For every codec use infinite precision or uniform midpoint quantization with 2, 3, 4, 6, 8, 10, 12 or 16 bits, without noise. Also test normalized independent uniform channel errors bounded by .001 and .01, with infinite precision, 4 and 8 bits. Share the same underlying draws within each fold using NumPy PCG64(417030+fold) on the 480 by 96 evaluation grid, first ten entries per row for ten-coordinate codecs. Apply noise to the normalized signal, clip, and quantize with saturation. Repeat the three calibrated physical boundary modes at fixed monetary errors bounded by .001 or .01 and infinite precision or 8 bits. These are channel errors before the analog-to-digital converter, not random digital bit flips. Use no tuning or held-out selection.

For clean discrete codes count the unavoidable disagreements with the Gaussian teacher for any deterministic per-row decoder from empirical code collisions inside each fold. Bound kernel errors via inverse cells and test interval argmax certificates. In the noiseless teacher compute a sufficient normalized error radius via pairwise margins and kernel-space L1 weight differences. Independently replay at least four and eight bits, clean and .01 normalized noise, using an alternate projection, physics implementation and ridge solution. Single CPU 0. No throughput claims.
