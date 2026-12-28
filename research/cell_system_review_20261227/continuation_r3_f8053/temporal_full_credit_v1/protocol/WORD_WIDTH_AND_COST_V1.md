# Reverse v1 word-width and allocation review, before measurement

All stated magnitudes below are real-unit bounds; multiply by Q=2^40 for an i64 word. The largest positive representable real magnitude is just below 2^23. Arithmetic uses checked i64 operations, but guards must precede divisions and unsafe products rather than depend on an overflow trap.

Stored adjoints are bounded by 4096, accumulated gradients by 65536, affine primal features by 16, weights by 8 and head errors by 64. A gradient outer-product term is at most 16*4096=65536, so its addition to a previously guarded accumulator is at most 131072 before the next guard. A transpose affine product sums at most 64 terms of 8*4096, bounded by 2097152; each partial sum obeys the same bound.

The RMS pullback first checks each normalized primal coordinate <=16 and each incoming normalized adjoint <=4096. Its dot product has magnitude <=64*16*4096=4194304=2^22, below the signed-i64 real ceiling. The mean is <=65536, so |U_i-n_i*mean(n*U)|<=4096+16*65536=1052672. Before qdiv, require |numerator|<=qmul(4096Q,root). The existing root is positive and <=16Q; the test's product is <=65536Q, and the resulting quotient is <=4096Q. Thus the restoring division never first constructs an overflowing output.

The mix cotangent is guarded at 4096, gate in [0,1], and |boundary|<=3.75. The current b cotangent addition is <=4096+6*4096=28672 before its 4096 guard. Gate-preactivation products are <=15360 before multiplication by sigmoid factors. Local partials have the existing 32 bound, so two state-partial products sum to <=262144 before the drive/time adjoint guard. Prior-state products use coefficients <=1 and guarded B,R, yielding <=8192 before their guards. Adding direct residual and RMS cotangents is <=8192 before its guard.

Loss accumulates at most 16*28*64^2/2=917504 real units, strictly below 2^20; no loss guard is relied upon after an overflowing square. Existing scalar partial polynomial and exp arithmetic remains covered by the separately frozen credit word-width review.

The full output is 80677 words (645416 bytes). One owned work buffer adds eight D-vectors, four D-vectors of scalar partials and 28 head errors: 796 words. Work is 81473 words (651784 bytes). Caller max input is 38452 words (307616 bytes), caller output is 645416 bytes; sum of owned work plus both caller ranges is 1604816 bytes. Code, stack, allocator/page rounding and reference-process memory are separate costs. Each foreign range is below the unchanged 1048576-byte ABI ceiling; no compiler or permission change is required.

Forward compute temporarily uses scratch beyond its 42696-word output. Only after compute returns is that region reused for the full gradient and reverse scratch. The complete primal trace and final-state prefix remain intact. Native reverse starts with explicit zeroing of its gradient/cotangent buffers; it does not depend on prior calls.
