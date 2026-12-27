# Binary64 HIA integer implementation preparation

This directory adds a new isolated numerical primitive for the 53-coordinate continuation readout used by the LS159 study. It does not alter the old binary32 qualification, deploy a service, replace NumPy/BLAS inference, or assert end-to-end model gains.

The code-generating scaffold derives from the project's frozen RN32 BUILD_HIA.py (13480 bytes, SHA256 b9f82a0b43a27a347757a6bab884605c5418bc1995ad4f7c7332ad2afdf32613). The RN-even terminology and software-floating-point context were checked against John Hauser's primary SoftFloat documentation: https://www.jhauser.us/arithmetic/SoftFloat-3/doc/SoftFloat.html . No SoftFloat implementation was copied into this generator.

## Interface

The qualified entry menu, still awaiting fixtures and execution, is f64_add_rne(readbuf16, mutbuf8), f64_mul_rne(readbuf16, mutbuf8), and f64_dot53_rne(readbuf848, mutbuf8). All return u32 status: 0 finite result, 1 nonfinite/invalid numerical input, 2 overflow that would round to infinity, 3 incorrect extents. Any refusal leaves the entire output buffer unchanged. The fixed dot layout is 53 little-endian binary64 x words followed by 53 w words, ordered separate RN multiplication and RN addition from +0. This is not an FMA or a BLAS equivalence contract.

Internal u64 routines reserve nonfinite words 0x7ff8000000000001 and 0x7ff8000000000002 for statuses 1/2; successful words are always finite and cannot collide. These are internal status markers, not a NaN-propagation implementation. Externally inputs/outputs are bytes, avoiding numeric-JSON loss for 64-bit words.

## Two-limb exact product

After normalization, 2^52 <= A,B < 2^53. Write A=a0+2^32*a1 and B=b0+2^32*b1, with a0,b0<2^32 and a1,b1<2^21. The four products p00, p01, p10, p11 fit in unsigned 64 bits; cross=p01+p10<2^54. Put middle=(p00>>32)+(cross & (2^32-1))<2^33. Then

lo=(p00 & (2^32-1)) | ((middle & (2^32-1))<<32),
hi=p11+(cross>>32)+(middle>>32).

These equations give A*B = lo + 2^64*hi exactly. hi<2^42 since A*B<2^106. All shifts use explicit in-range counts, and each left operand's range proves no high bits are discarded; the HIA checked shift name alone does not prove this.

When hi>=2^41 the product's leading bit is 105, else 104. Select d=50 or49 respectively. Then (hi<<(64-d)) | (lo>>d), with sticky from the lowest d bits of lo, is the exact shift-right-jam of the 106-bit product. It lies in [2^55,2^56), so no lost-information left normalization follows. The result exponent is E_A+E_B-1023+high, in [-1125,3070]. Subsequent underflow requires only more right-jam operations.

## Addition and packing bounds

Finite raw significands are below2^53; multiplying by8 produces less than2^56, and their sum is less than2^57. Effective exponents before addition are1..2046. Absolute-word sorting ensures nonnegative subtraction even though both arithmetic alternatives are evaluated before SSA select. Opposite-sign cancellation returns +0; -0+-0 retains -0.

The packer accepts sign<=1, exponent[-1200,3200], and extended mantissa<2^57. It handles one right carry, finite left normalization, gradual underflow, three-bit nearest/even rounding, and the normal/subnormal boundary. The finite maximum is 2^1024-2^971; the overflow midpoint is 2^1024-2^970, with the upper even endpoint causing overflow status. Independent Fraction-lattice fixtures and detailed rounding proof remain separate work.

## Status

Preparation emits source bytes only. No arithmetic cases, Core execution, native execution, models, worlds or fits have been run by this stage. Static admission and independent finite-case qualification will be recorded separately after a frozen protocol review.
