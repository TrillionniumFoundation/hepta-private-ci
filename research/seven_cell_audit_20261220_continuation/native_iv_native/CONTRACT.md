# Native IV-W192 contract

This is a new functional profile for a two-dimensional backward-Euler parameter
estimator. The actual drive **U** and the instrument **W** occupy different input
fields. The previously published `native_iv_design` uses the specialization W=U;
its 22-byte source and host-only evidence do not qualify this 26-byte native ABI.
The native estimator produces a candidate. It does not grant admission, infer
instrument validity, or change an owner, observation frontier, or learned model.

## Entry and input

`f0(readbuf source, mutbuf output, mutbuf workspace) -> u32` is the only qualified
entry. The Linux x86_64 caller supplies three separately owned, disjoint buffers.
The wrapper makes byte copies and retains their full contents and adjacent
16-byte canaries before and after every call.

Workspace is exactly 16 little-endian bytes, `<QHhI>`:

| Offset | Type | Meaning |
|---|---|---|
| 0 | u64 | n, from 0 through 512 |
| 8 | u16 | prior lambda Q8, from 64 through 512 |
| 10 | i16 | prior omega Q8, from -768 through 768 |
| 12 | u32 | version, exactly 1 |

The source is exactly `26*n` bytes. Each row is `<iiiiHhhhh>`:
`Hx, Hy, Zx, Zy, T, Ux, Uy, Wx, Wy`. H and Z are Q24 states with Euclidean norm
at most 8: their integer squared norms are at most 2^54. Each individual integer
coordinate is checked against ±2^27 before squaring. T is Q8 elapsed time in
[0,512], so physical elapsed time lies in [0,2]. U and W are Q12, each coordinate
in [-4096,4096]. T=0 is accepted. A nonempty old 22-byte row stream fails the
exact-length check. The two formats are never inferred from payload length.

All headers, source length and every row are validated before any output write.
The workspace is read-only on every outcome even though its HIA type is mutbuf.
Prior parameters are validated but do not regularize the IV solution. A caller
retains its prior when the operator returns HOLD.

## Exact equations and output

Let J(x,y)=(-y,x). All of these equations use integer input coordinates:

\[
 R=Z-H-16TU,\quad A=\sum T^2 W\cdot Z,\quad
 B=\sum T^2(JW)\cdot Z,
\]
\[
 C=-65536\sum T W\cdot R,\quad
 E=65536\sum T(JW)\cdot R,\quad Q=\sum T^2\|W\|^2.
\]

The moment equations for the Q8 parameter integers are
`[[A,B],[-B,A]] [L,O]^T = [C,E]^T`. Thus
`D=A*A+B*B`, `N_lambda=A*C-B*E`, and `N_omega=B*C+A*E`.
All accumulation, products, signs, comparisons and final quantization execute
as HIA instructions. Python emits instructions, copies observations and decodes
results; it never supplies precomputed moments or candidate coefficients.

Output must be exactly 240 bytes. A candidate writes all 240 bytes and returns
240. HOLD returns 0; rejection returns 0xFFFFFFFF. HOLD and rejection preserve
all bytes of all three buffers. Success preserves source and workspace.

| Offset | Bytes | Candidate field |
|---|---:|---|
| 0 | 4 | u32 version 1 |
| 4 | 4 | u32 candidate status 1 |
| 8 | 2 | u16 lambda Q8 |
| 10 | 2 | i16 omega Q8 |
| 12 | 4 | u32 n |
| 16 / 24 | 8 / 24 | i64 sign / 12 little-endian u16 magnitude limbs of A |
| 48 / 56 | 8 / 24 | sign / magnitude of B |
| 80 / 88 | 8 / 24 | sign / magnitude of C |
| 112 / 120 | 8 / 24 | sign / magnitude of E |
| 144 | 8 | u64 Q |
| 152 | 24 | unsigned D |
| 176 / 184 | 8 / 24 | sign / magnitude of N_lambda |
| 208 / 216 | 8 / 24 | sign / magnitude of N_omega |

Signs are -1, 0 or +1, and sign zero is equivalent to magnitude zero. D=0 is
equivalent to A=B=0. The validation pass accumulates exact A and B in SSA values
using a signed high word and a low 32-bit word. This preflight detects both
trivial zero information and complete signed cancellation without writing output.
Only D>0 enters the output-backed moment pass and product construction.

For either parameter the output is clip(floor(N/D+1/2)): lambda in [64,512] and
omega in [-768,768]. Ties go toward positive infinity, including negative ties.
There is no division implementation: a greatest-k bisection compares
`2N >= (2k-1)D`. The lower endpoint is the clipping fallback, even when every
tested predicate is false. Lambda needs at most 9 iterations and omega at most
11. These are exact integer comparisons, without floating-point tolerances.

## Full legal-domain bounds, including prefixes

Write M=2^27. The Euclidean bounds are `||U||,||W|| <= sqrt(2)*2^12` and
`||R|| <= (8+sqrt(2))*2^25`. The triangle inequality applies to every prefix;
the bounds below do not rely on cancellation.

| Quantity | Bound | Arithmetic used |
|---|---|---|
| each R coordinate | 9*2^25 in magnitude | checked i64 |
| W dot R or (JW) dot R | 18*2^37 < 2^42 in magnitude | checked i64 |
| each T^2 W dot Z / cross term | < 2^58 in magnitude | checked i64 |
| high word of prefix A/B | magnitude < 2^35, low word < 2^32 | checked i64/u64 |
| Q | <= 2^52 | checked u64 |
| norm of (A,B) | <= sqrt(2)*2^66 | 12-limb signed magnitude |
| D | <= 2^133 | 12 limbs; equality is possible |
| norm of (C,E) | <= (8*sqrt(2)+2)*2^71 < 2^75 | 12-limb signed magnitude |
| absolute uncancelled products per numerator | <= (16+2*sqrt(2))*2^137 < 2^142 | 12 limbs |
| doubled numerator / threshold product | < 2^143 / < 2^144 | streaming limb comparison |

The bound for E uses the joint (C,E) norm. The tighter E-only bound that uses
`(JU) dot U = 0` in the W=U specialization does **not** apply for independent W.
Using W for projections while retaining U in R preserves the joint bounds.
The threshold coefficient is at most 1537 in magnitude, so `1537D < 2^144`.
144 magnitude bits suffice for these bounds; 192 bits are chosen for aligned
24-byte magnitudes and 32-byte sign/magnitude slots, not as a minimal width claim.

The scalar-times-small limb path has a factor at most 2^25. Its digit product
plus carry is below 2^41. In base b=65536, each full-product column contains at
most 12 products, carry at most 12*(b-1), and total below 12*b*(b-1) < 2^36.
Magnitude add uses a digit total at most 131071. Subtract uses signed digit
differences in [-65536,65535]. Scaled threshold columns are below 2^27. The
signed high/low preflight uses exact two's-complement decomposition and a carry
from the low 32 bits; the signed high value cannot approach i64 overflow.

Full multiplication streams 12 Comba columns. It is used only for the internally
bounded A/B/C/E operands and the bounded accumulators above. This is not an API
for arbitrary 192-by-192 multiplication with a 192-bit result. Source and
destination slots are disjoint; no product source is overwritten during a fold.

The legal W=U boundary witness remains part of the larger domain: 512 identical
rows H=(M,0), Z=(-M,0), T=512, U=W=(4096,4096) give D=2^133,
N_lambda=-18*2^137 and N_omega=2^138. It proves that a 128-bit implementation
cannot cover this ABI. It does not by itself test the distinct-instrument path.

## Scope of a future qualification

The fixed, independently authored reference frames must exercise W distinct
from U, W=0 with U nonzero, U=0 with W nonzero, signed cancellation, coefficient
projection, full-domain bounds, invalid fields, exact lengths and zero-write
outcomes. Native byte results are compared with a separately derived Fraction
oracle only after the native call returns. Raw payloads and canaries are retained.
Additional reference-only ratio probes do not count as native coverage.

IV consistency requires appropriate orthogonality of the **weighted** instrument
against the residual, and adequate population excitation. Separating U and W
makes this expressible; the operator cannot establish it from an input record.
An adaptive controller may choose U using noisy H, so U is not automatically a
valid instrument. Adaptive T, quantization and finite-sample ratio bias also
require their own analysis. D>0 is merely finite-matrix nonsingularity, not a
weak-instrument guarantee. No general learning quality, stability under adopted
parameters, statistical superiority, seven-role differentiation or RSI claim
follows from arithmetic qualification. Evaluation/admission and owner lineage
remain separate responsibilities.
