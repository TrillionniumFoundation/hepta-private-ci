# Pre-qualification word-width and derivative review

This review precedes the first credit execution. It is additional to the
frozen numerical contract, not a change to its acceptance targets.

## Guards and the operations before them

Forward parameters, states, rows and RMS inherit v2 admission. Thus normalized
coordinates are at most 8.001 in magnitude; drive row L1 <=2.1 with bias <=.251
implies y=max(.825-drive,0)<18. The expression 9y may reach nearly 162 and
1-4y nearly -71: neither is incorrectly covered by the old forward-only
64-operand shorthand.

Before the adjoint guard, head errors are checked against 64. A head weight
has magnitude <=7 by its row L1 cap, so each hidden adjoint satisfies
|U_d| <=28*7*64=12544 <16384. Each output weight is below .01, an intentionally
looser exact bound than the rounded .009 row cap. Hence
|W_out^T U| <=64*.01*12544=8028.16 <8192.
Multiplying by residual scale and gate (each <=1), then by 6, is below 49152.
Only after those safe calculations does the native guard require |A_b|<=16.

Loss accumulation before averaging is bounded by
16*28*(64^2)/2*Q =917504Q <2^60.
A gradient contribution is at most 16*4096Q; the sum over 16 events is at
most 1048576Q =2^60. Eligibility is guarded at 4096 before its gradient use.
Before the updated-eligibility guard, its two carried terms and local forcing
are bounded by (1+.25)*4096Q+32*8.001Q <5377Q, far below i64 range.

The exact local partial equations admit conservative pre-guard intermediates
below 512Q. For example syntactic bounds are hit_drive<19, put_drive<162,
|call_drive|<15, |deq|<38, |dsteady|<110, |dda|<21,
|dgap|<20, |dI|<24, |dg|<9.2 and final local partial magnitude <160.
These loose bounds do not rely on the final partial guard 32.
The exact phi derivative is bounded by exp(1/4)/2<.643. Its degree-15
series, coefficient rounding and Horner truncation add less than 128q,
so its native magnitude remains below 1.

For a native split multiply with operands bounded by M*Q and N*Q, its
positive whole/fraction decomposition sums exactly to floor(|xy|/Q).
Its large partial products and partial sums are nonnegative and no greater
than that result; the 20-bit fractional terms are below 2^41.
Here every relevant M*N is below 2^23:
- ordinary forward primitives retain their earlier proof;
- local derivative arithmetic is conservatively below 512*512;
- eligibility coefficient products have one bounded coefficient;
- the largest gradient pair is 4096*16;
- U multiplies an output coefficient below .01;
- the pre-guard output adjoint multiplies scales no larger than one.
No multiplication of two unconstrained 49152-sized adjoints occurs.
All products are therefore below signed i64 maximum, and the largest
loss/gradient sums are <=2^60. Offsets fit the declared byte buffers.

## Continuous clipping and completeness

An independent root review checked the local derivative formulas and the
W_heads^T then W_out^T adjoint order. With z=exp(-y),
2A+3U-W=1 and
call_y=z[3A(1-z^2)+(4U-W)(1-z^3)-4Wy z^3].
Since 1-z^3>=3y z^3 and 12U>=7W, call_y>=0. Call rises from 0 to 1,
so continuous endpoint clipping does not discard an interior derivative.
Put and hit have their already reviewed endpoint ranges and smooth limits.

Only last-layer drive/time parameters vary. Its normalized input and gate
are generated from the frozen first layer and frozen gate matrix, so their
derivative with respect to these target parameters is exactly zero.
The two carried eligibility states per parameter therefore capture the full
temporal dependence for all 8,320 selected coordinates.

## Exact storage accounting

At T=16, request bytes are 440736, output bytes 541256, and the native-owned
work buffer is 544552 bytes. Work includes all forward traces, 8320 gradients,
16640 tangent states, loss, all 28 head errors, both 64-dimensional adjoint
vectors and 256 local partials. These are not hidden from cost accounting.
The foreign buffers together with the work buffer total 1526544 bytes,
excluding Python, linker/loader metadata and native stack frames, which are
reported separately by environment and build receipts.
