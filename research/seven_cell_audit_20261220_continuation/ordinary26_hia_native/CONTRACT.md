# Ordinary26 on the existing HIA Q12 dot entry

## Scope and fixed inputs

This is a finite functional-equivalence qualification of the already strong, frozen
ordinary26 baseline inside an existing native HIA numerical entry. It is not a new
learning result, a new independent benchmark, recursive self-improvement, a deployed
cell lifecycle, or evidence that neural/biomimetic models are generally inferior.

Reuse `hia/memory_cell_q12_dot.hepta` unchanged from product commit
e20ab931d1ebe5c4facf218a1e08df998b90c58c (Git blob
d0d61370940d67243e8ff58880ed2f2951384f98, SHA256
1a23bff0c3f29894794950cae4b3f4bd0257ac400059103c90cd079b9e33430d).
The dot phase is an existing separate API. The later hard-tanh clipping and logits
phases are not part of an affine ordinary26 margin. No new HIA syntax or kernel
algorithm is introduced. The build changes only the module header to the existing
selfhost_elf object-output convention; both exact original and prepared bytes are retained.

Compiler source is fixed ef784f65c50bcc3c72ffffbb715caadcf0f96b44. Rebuilt B3 must
be exactly 679927 bytes / SHA256
8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a.
No seed-only, alternative compiler or Python dot may substitute for native execution.

Use all 24 frozen ordinary26 models, their original scalar alpha profiles, and
2 tasks x 2 families x 64 confirmation rows per model (6144 rows). The current
inputs are the explicitly labeled deterministic reproduction of the original
sealed regularization-v2 protocol after its execution host went offline:
source pin 5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331,
fit pin 11d982ca4adb9de48da51f8dc002a72499979deb9e4d47a86d590d876c34d0b0,
calibration pin 840325df70508471c5128acf7acf387cf0cbe727e10510b0377d19a0e40bb5d3,
result pin 28ec8a398350b1fd1e1ca5a34e9fdf9b37be0e8a979e98d7014170cbd6752546.
Those rows are reused for numerical qualification. No new fitting, calibration,
panel generation, selection or parameter tuning is allowed in this slice.
The original source public_features, load_fits, load_profiles and metric functions
are reused under source/phase/file identity checks.

## Quantizer and explicit HOLD

Fix R=16, Q=4096, n=26. R is a wrapper design choice made for this slice after the
original research; it is not claimed to have been chosen before seeing any related
confirmation results. Gaussian inputs have no global finite bound.
A row is admitted only if finite, shape [26], and every |phi_i| <= R.
Out-of-domain rows produce HOLD before native execution; never clip or silently drop.
A finite [26] head uses W=the smallest power of two >= max|beta_i|; if all beta are
zero, W=1. Its binary scaling exponent must make RW/Q^2 normal and leave 29 integer
significand bits within the finite binary64 exponent range.

F_i = round_ties_even(Q phi_i / R), Y_i = round_ties_even(Q beta_i / W).
Python only constructs checked input bytes and performs the declared dequantization/
calibration/scoring. Independent Fraction.from_float oracles verify each rounding.
Both integer vectors lie within [-4096,4096].

## Native ABI and arithmetic bound

The original f0(readbuf, mutbuf, mutbuf)->u32 is called as six pointer/byte-length
arguments with ctypes.c_uint32 return. Caller-owned buffers are distinct and guarded.
Weights are 26 little-endian int16 (52 bytes), feature workspace likewise 52 bytes,
and output is 16 bytes: little-endian [2^40 + S, 0], S=sum(F_i Y_i).
Success returns 16. Invalid shapes/ranges return 0xffffffff with all mutable bytes
unchanged. Inputs and all surrounding guards must remain unchanged on every call.

|S| <= 26*4096^2 = 436207616 < 2^29. The bias and signed difference are exact integers.
m_native = (RW/Q^2) S. Since the multiplier is a power of two and the explicit exponent
condition prevents overflow/subnormal scaling, this conversion is exact in binary64.
The verifier checks equality as a Fraction, not merely a floating tolerance.

## Exact error and scoring conditions

For binary64 inputs interpreted as exact rationals, m = sum(phi_i beta_i).
Rounding yields |delta_phi| <= R/(2Q), |delta_beta| <= W/(2Q). Expanding the product gives

epsilon = R/(2Q) sum|beta_i| + W/(2Q) sum|phi_i| + 26 RW/(4Q^2),
|m_native - m| <= epsilon.

Calculate epsilon and all comparisons as exact Fractions; retain numerator/denominator.
Any float display of a bound rounds upward. Separately record saved NumPy dot error
|m_saved-m| and native/saved scalar-calibration rounding. Preserve the original alpha,
including alpha=0 and the original positive-margin (>0) class-1 rule (zero is class 0).
For calibrated native float c, use |c-alpha*m| <= alpha*epsilon+rounding(c).
Comparisons with saved float margins add their independently measured discrepancy.
Only rows whose saved |margin| exceeds that conservative comparison bound are certified
to preserve class; report every actual flip and every uncertified row.

Binary logistic NLL is 1-Lipschitz in margin, probability is 1/4-Lipschitz, and binary
Brier loss is at most 1/2-Lipschitz. Mean exact margin bounds imply corresponding mean
score bounds. Numeric metric comparisons retain a separate stated rounding allowance;
they do not replace the exact per-row proof. Report raw and calibrated old/new-task
scores, mean/maximum margin differences, all sign flips and HOLD rows.

## Acceptance and cost

PASS requires all 6144 designated rows admitted, exact native integer oracle equality,
all exact quantizer/dequantizer/error checks, preserved buffers/guards, all source and
upstream identities unchanged, original profiles retained, and zero flips among the
certified rows. Uncertified flips are reported; no improvement is required or claimed.
Also exercise minimal caller shape/range HOLD and native malformed-buffer rejection
controls; these are ABI tests, not additional benchmark samples.

Report 6144 scientific native dot calls separately from ABI control calls, native
call elapsed time (including ctypes boundary, not a performance benchmark), total
qualification wall/CPU and host scoring costs. The tensor buffers total 120 bytes
per call; this is not process RSS or the entire system memory cost. Compiler recovery,
native build, full-protocol reproduction and this numerical qualification remain
separate cost categories. No durable candidate publication, adoption or runtime
configuration changes occur.
