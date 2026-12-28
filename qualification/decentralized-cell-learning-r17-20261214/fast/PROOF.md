# Bounded integer Q24 certificate acceleration

## Claim and scope

Engine A computes the same Q24 numerators, residual, proposed action and
sufficient acceptance predicate as the pinned R16 reference on its admitted
state profile. A refused decision stays refused. The change does not tighten
the certificate, change the ridge problem, change training data or improve
model quality. Binary64-exact certification delegates to R16 unchanged.

The admitted profile is binary rows, dimension `1 <= d <= 128`, between 2 and
64 outputs, at most `N = 1,000,000` live rows, integer ridge
`1 <= lambda <= 1,000,000`, and Q24 coefficients of magnitude at most 8.
State validation, row identities, insertion/deletion, moment maintenance and
state versions are inherited from the hash-verified R16 implementation.
This remains an in-process, single-threaded numerical reference. It does not
establish a distributed authorization or consensus boundary.

## Exact bit-level quantization

Let `D = 2^24`. For a finite normal binary64 number, let `E` be its stored
exponent and `M = 2^52 + fraction_bits` its unsigned significand. Its absolute
value multiplied by D is exactly

\[
 |w|D=M 2^{E-1051}.
\]

For `E < 998`, this value is strictly below one half, so the rounded numerator
is zero; this includes all subnormals. For `998 <= E <= 1026`, write
`s = 1051-E`, which lies between 25 and 53. Exact nearest rounding, with ties
away from zero, is

\[
 u=(M\mathbin{\mathrm{div}}2^s)
   +\left((M\mathbin{\mathrm{div}}2^{s-1})\bmod2\right).
\]

The second term is one precisely when the remainder is at least half the
divisor. Apply the original sign to u. Values with `E > 1026` are at least 16
in magnitude and must fail the coefficient cap; values in exponent 1026 are
rounded first and then tested against `8D`. This preserves R16's acceptance of
values just above 8 that round to exactly 8. Negative zero rounds to integer
zero. Nonfinite or non-binary64 inputs fail before this calculation.

All shifts and sums are unsigned integer operations on the original bit
pattern. No floating addition of 0.5, tolerance, or floating-to-integer rounding
mode is used. The independent check covers halfway values, their adjacent
binary64 neighbors, every power-of-two exponent boundary, and sampled raw bit
patterns against `Fraction.from_float` arithmetic.

## Primal products fit signed 64-bit integers

The exact moments are `G = lambda I + X^T X` and `T = X^T Y`, with one-hot Y.
Every Gram entry is at most `N+lambda`, every RHS entry at most N, and every
Q24 numerator has absolute value at most `8D`. Therefore each residual entry
of `R = GQ-DT` has absolute value at most

\[
 R_{\max}=D[8d(N+\lambda)+N]
 \le 34,376,515,584,000,000 < 2^{55}.
\]

Every product and partial sum of the Gram product is bounded by
`d(N+lambda)8D`, before the final bounded subtraction. Thus the implementation
may use int64 for this operation without wrapping. Residual-column differences
have magnitude below `2^56`, also safely within int64. For a binary query,
each integer score has magnitude at most `d8D <= 2^34`; two scores differ by
at most `2^35`. All score products, sums and score differences fit int64.

The helper independently checks `width * max_abs(left) * max_abs(right)`
using Python integers. If this bound exceeds `2^63-1`, it computes the entire
product with Python integers. This generic fallback is tested but is not
needed for primal products of a valid admitted Q24 state.

## Squared quantities have separate range proofs

For a candidate winner a, compute the exact residual-column differences
`delta_b = R[:,a]-R[:,b]`. If
`d * max_abs(delta)^2 <= 2^63-1`, every squared term and the sum of squares
fits int64. Otherwise the sums of squares use Python integers. The decision
bound is `B = ||x||^2 ||delta_b||^2`, where a binary query has
`||x||^2 = sum(x) <= d`.

The vectorized decision branch is entered only if the largest row-norm times
the largest residual squared norm is within int64. A separate check ensures
the residual norms themselves fit int64 even when every query is zero. Let
`Bmax` bound all B in that group and set

\[
 t=\left\lfloor\frac{\lfloor\sqrt{B_{\max}}\rfloor}{\lambda}\right\rfloor.
\]

For any positive integer gap `g > t`, `g lambda` exceeds
`floor(sqrt(Bmax))`, hence `g^2 lambda^2 > Bmax >= B`. This accepts without
forming a potentially large square. For `0 < g <= t`, the computed square
`(g lambda)^2 <= Bmax <= 2^63-1`, so direct int64 multiplication is safe and
the strict comparison is exact. Remaining large-bound groups use Python
integer comparisons. Equality is never accepted as strict dominance.

At the full profile limit the largest decision bound is below `2^126`; a
future independently checked native implementation could use wider integer
arithmetic. This implementation makes no dependence on availability or
correctness of native 128-bit matrix kernels.

## Why a successful predicate certifies the exact ridge action

Let `Wstar = G^-1 T` denote the exact rational ridge solution. Since
`G >= lambda I`, its inverse has spectral norm at most `1/lambda`. For a
query x and actions a,b, let `g = x^T(Q[:,a]-Q[:,b])`. Then

\[
 D x^T(W^\star_a-W^\star_b)
 =g-x^T G^{-1}(R_a-R_b),
\qquad
 |x^T G^{-1}(R_a-R_b)|
 \le \frac{\|x\|\,\|R_a-R_b\|}{\lambda}.
\]

Thus `g > 0` and `g^2 lambda^2 > B` imply strict superiority of a over b
for the exact ridge solution. If `g = 0` and `B = 0`, the exact scores tie;
accepting this comparison only when `a < b` preserves the first-index rule.
The proposed winner is itself the first maximum of exact integer candidate
scores, so all comparisons are the same as R16. When T is zero the exact
ridge solution is zero and first-index action zero follows directly.

The floating RLS or Cholesky candidate is not the oracle in this argument.
Its arbitrary error enters R and can cause refusal. Both candidate and
fallback solves must pass the same exact certificate.

## Conditional matrix-kernel option

Engine B additionally permits a CPU binary64 matrix multiplication when
`width * max_abs(left) * max_abs(right) <= 2^53`. For nonzero products this
also bounds each input and each product within the consecutive-integer range
of binary64. Ordinary dot-product accumulation or FMA then represents every
product and partial sum exactly, in any accumulation order. Returning to
int64 is exact. The proof does not cover algebraic cross-dot reorganization
or internal reduced precision: see BACKEND_CLARIFICATION.md. Engine B is a
conditional backend result; Engine A is the unconditional integer result.

## Cost accounting and immutable snapshots

The original replay owns all timing boundaries. Each measured run includes
state construction, row membership and exact moment updates, the inherited
floating recurrence, candidate transcription, residual construction, all
copies, norm caches, certification, actual fallback solves and certification,
snapshot capture, branch counters, and ordinary loop overhead. The decision
norm cache belongs to an immutable witness and never survives a state version
change. Exposed diagnostic arrays are copies; internal arrays are owned and
read-only, following R16's numerical-reference contract.

Independent state reconstruction and output comparisons remain outside the
measured loop, as in R16. Input loading, the unit oracle, output serialization
and cloud startup are also outside these computational timings. Wall and CPU
times, phase costs, refusals and exact output hashes are retained separately.
The speed of this narrow certificate does not imply a BP training advantage,
novel task utility, privacy protection, consensus safety, or a foundation model.
