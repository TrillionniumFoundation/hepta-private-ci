# Native backward-Euler local VJP, v1

## Claim and derivative

This is a Linux x86_64 HIA Core numerical kernel, built with the existing pinned
B3 compiler. It computes a local vector-Jacobian product of the **smooth,
unrounded** two-coordinate backward-Euler model, evaluated at quantized inputs.
It does not differentiate the Q24 rounding map, update parameters, implement an
optimizer, establish online eligibility learning, or demonstrate RSI.

Let J=[[0,-1],[1,0]], A=(1+delta*lambda)I-delta*omega*J and B=A^-1.
The caller supplies saved next state z and successor adjoint alpha. Then

    beta = B^T alpha
    g_lambda = -delta beta dot z
    g_omega  =  delta beta dot Jz
    g_drive  =  delta beta.

The native kernel rounds beta to Q16 first and uses that rounded beta for the
four parameter/drive contributions. Every rounding is nearest, ties toward
positive infinity. No clipping occurs. Exogenous drive is assumed; a drive
depending on state or parameters needs its own chain-rule term. Loss gradients
at intermediate states must be added by a caller that rechecks the adjoint
bound. Shared-parameter contributions need a separately bounded accumulator.

## Byte ABI

Entry f0(readbuf source, mutbuf output, mutbuf workspace)->u32; each buffer is
passed as pointer and byte length. The caller owns disjoint buffers. All fields
are little endian. Source and workspace are preserved.

| Buffer | Exact bytes | Layout |
|---|---:|---|
| source | 16*N | N rows: z_x:i32 Q24, z_y:i32 Q24, alpha_x:i32 Q16, alpha_y:i32 Q16 |
| output | 24*N | N rows: beta_x, beta_y, g_lambda, g_omega, g_vx, g_vy, all i32 Q16 |
| workspace | 16+4*N | T:u64, N:u64, followed by N rows L:u16, O:i16 |

N is in [1,512]. T in [0,512], L in [64,512], O in [-768,768].
delta=T/256, lambda=L/256, omega=O/256. Saved state and successor adjoint
have Euclidean norm at most 8, checked exactly on their integer coordinates.
Full-batch validation precedes all writes. Invalid shape/header/row returns
0xffffffff without modifying any buffer; success returns 24*N. Aliased buffers
are outside this caller-owned ABI, not dynamically detected by the kernel.

## Integer range proof

Let S=2^24 and Q=2^16. Integer a=65536+L*T is at most 327680;
|b|=|O*T| is at most 393216. D=a*a+b*b is in [2^32,2^38).
For |alpha_i_integer|<=8Q=2^19, each pullback numerator
65536*(a*alpha_x +/- b*alpha_y) has absolute value below 2^55.
Adding floor(D/2) remains below 2^55. Rounding uses signed division/remainder
with the explicit negative-remainder floor correction.

The exact B is a scaled rotation with norm at most 1, so each rounded beta
coordinate has magnitude at most 8Q. Each |z_i_integer|<=8S=2^27.
The conservative two-product bound for a parameter numerator is
512*2*(8Q)*(8S)=2^56. Its rounding shift is 2^31, hence magnitude <2^57.
The denominator is 256*S=2^32. Drive products have magnitude <=2^28.
All checked i64 arithmetic, including validation squares, stays below 2^58;
outputs fit i32. Rejection checks precede any products needing admitted bounds.

## Error bounds and composability

For the exact smooth VJP at these same quantized z/alpha/T/L/O, each beta error
is <=1/(2Q). For lambda and omega the absolute error is bounded by

    delta*(abs(z_x)+abs(z_y))/(2Q) + 1/(2Q) < 12/Q.

Each drive-gradient error is <=(delta+1)/(2Q)<=1.5/Q. Bounds cover the staged
beta rounding, not only final rounding. They do not include parameter-grid
conversion, z quantization, or quantization of an externally supplied adjoint.
The Fraction oracle separately verifies exact staged integer results.

At T=0 beta equals alpha exactly and all four contributions are zero. For
positive T, ||B||<=1/(1+1/1024); the radius-8 contraction margin exceeds the
maximum vector rounding error sqrt(2)/(2Q). Thus beta remains admissible for
the next local call without an additional loss gradient. For a saved trajectory
and terminal-only loss, the reverse recurrence's norm error satisfies

    e_t <= ||B_t||*e_(t+1) + sqrt(2)/(2Q).

The validation also executes the existing native Q24 forward kernel, saves its
states, and applies this native VJP backward. Its smooth-shadow reference uses
the same saved quantized states. This validates numerical composition; it is
not the exact derivative of the discrete integer trajectory.

## Frozen execution and acceptance

Compiler source revision: ef784f65c50bcc3c72ffffbb715caadcf0f96b44.
B3 SHA-256: 8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a.
Existing generic and forward source emitters are independently pinned. Build
receipts capture all source hashes, the actual compiler receipt, object and
library identities, and linker command. The caller verifies these identities
before ctypes execution. Traces preserve raw before/after buffers and canaries.

Acceptance requires native compilation and execution; exact agreement with an
independent Fraction oracle; exact rational satisfaction of local error bounds;
finite-difference checks using a separate dense linear solver; full-batch
zero-write rejection including an invalid last row; maximum width; and a native
forward/backward saved-trajectory check with the recursive error bound. Native
timing measures only ABI calls and cannot be used as an end-to-end speed claim.
