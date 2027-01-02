# Exactness and fixed-work proof

## Binary32 decoding

A normal word is (2^23+fraction)*2^(exponent-150); a subnormal is fraction*2^-149. Removing mantissa trailing zero bits changes only representation. Signed zeros map to zero. For admitted [0,1] words the canonical exponent lies in [-149,0]. Choosing the minimum exponent e within a window makes every admitted pixel an integer multiple of 2^e, with scaled integer at most 2^149.

## Quadratic identity

(C+w*(F-C)-T)^2 expands to r^2+2*r*d*w+d^2*w^2. Averaging gives the returned a,b,c exactly. The common denominator is n*2^(-2e). In particular a,c,delivered_mse lie in [0,1] and |b|<=2. Since w0 is in [0,1], ideal RGB values and ideal MSE remain in [0,1].

The delivered-minus-ideal pixel numerator is |q*(D_int-C_int)-p*(F_int-C_int)| with denominator q*2^(-e). Per-pixel maxima and cross-window fraction comparisons use integer arithmetic. Ties select the first encountered witness. No floating conversion or root is used.

## Integer bounds

n=12288=3*2^12 and e>=-149. The common denominator is at most 3*2^310 (312 bits). Nonnegative a/c/delivered numerators do not exceed it; the absolute b numerator is at most 3*2^311 (313 bits). q=2^41 and 0<p<q. The ideal MSE denominator is at most 3*2^392 (394 bits); individual signed terms and their partial sums remain below 396 bits. Pixel-error numerators need at most 191 bits; cross-window comparison products need fewer than 384 bits. The independent retained-integer gate of 512 bits therefore covers all fixed valid arithmetic. This does not reuse an old 256-bit/8192-operation contract.

The complete input requires 1671168 word validations, 3342336 dyadic decodes, 417792 pixel quadruple reductions, and 34 window returns. These are logical counts, not total interpreter operations, machine instructions, or a time guarantee.

## Domain

Whole-byte pins and previously inspected metadata identify this concrete archive. This is not a general Torch/pickle parser. Reconstructing stored mathematical values does not prove original training semantics, population quality, or charged costs. Continuous optimization, strong concavity and uniform floating-point error are separate methods. This reader supplies their exact coefficients and the observed fixed-weight delivery residual only.
