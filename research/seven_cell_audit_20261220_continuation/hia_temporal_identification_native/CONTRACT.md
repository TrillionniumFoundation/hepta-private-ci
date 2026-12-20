# Native bounded rot2 identification

This is the native counterpart of the independently specified
`../hia_temporal_identification/CONTRACT_ZH.md`. It computes the sufficient
statistics and candidate in HIA. Host code does not supply sufficient statistics
or estimated parameters. The initial publication is source only; actual build
and execution receipts are separate artifacts.

## ABI and validation

`f0(readbuf source, mutbuf output, mutbuf workspace) -> u32` uses valid,
caller-owned, pairwise-disjoint buffers. Workspace is readonly despite its Core
type. Its exact 16 bytes are `<QHhI>`: count `n`, prior Q8 damping `L`, prior Q8
rotation `O`, version `1`. Require `n <= 512`, `64 <= L <= 512`, and
`-768 <= O <= 768`. Source is exactly `22*n` bytes. Each `<iiiiHhh>` row holds
`Hx, Hy, Zx, Zy, T, Ux, Uy`. Output must be exactly 80 bytes.

Both integer state vectors lie in the closed ball of radius `2^27` (8 Q24
units); `0 <= T <= 512` is Q8 time; each Q12 drive coordinate is in
`[-4096, 4096]`. Check coordinate bounds before squaring: two arbitrary i32
minima squared and added could exceed signed64. Only admitted coordinates reach
the norm checks. Header/count validation precedes multiplying `n` by 22.

All rows, including zero-time rows and rows following an informative row, are
validated before any store. If no row has nonzero `T` and nonzero `Z`, return
`0` (HOLD) and change no buffer. Any invalid frame returns `0xffffffff` and
changes no buffer. Otherwise return `80`, change output only, and emit:

| Offset | Content |
|---|---|
| 0 | u32 version 1 |
| 4 | u32 status 1 |
| 8 | u16 candidate L |
| 10 | i16 candidate O |
| 12 | u32 n |
| 16–31 | D, eight little-endian u16 magnitude limbs |
| 32–39 | i64 sign of Nλ, -1/0/+1 |
| 40–55 | magnitude of Nλ, eight u16 limbs |
| 56–63 | i64 sign of Nω |
| 64–79 | magnitude of Nω, eight u16 limbs |

Zero magnitude has sign zero. A positive-D candidate equal to the prior still
returns 80; the owner must independently decide whether a change is useful.

## Statistics, signs and scales

With `J(Zx,Zy)=(-Zy,Zx)`, physical time `δ=T/256`, state `z=Z/2^24`, drive
`v=U/4096`, define the integer residual

`R = Z - H - 16*T*U`.

The native fold computes

`D = Σ T² (Zx²+Zy²)`,

`Nλ = -65536 Σ T (Zx Rx + Zy Ry)`,

`Nω = 65536 Σ T (-Zy Rx + Zx Ry)`.

The two unconstrained Q8 coefficients are `Nλ/D` and `Nω/D`. This follows from
the orthogonal columns `-δz` and `δJz`: their cross product is zero and both
normal-equation diagonal entries are the same. Thus coordinatewise nearest
integer with box clipping minimizes the discrete implicit-residual least
squares objective. It does not establish improvement in actual forward loss,
and observed next-state noise creates an errors-in-variables problem.

## Every arithmetic width

Admitted input gives `|Ri| <= 9*2^25`. Each norm is at most `2^54`; each signed
dot is bounded by `18*2^52 < 2^57`. Residuals, coordinate products, norms, and
dots fit signed64, as do their negations. The kernel never first evaluates
`T*dot`, `T²*norm`, or the full numerator in signed64.

Instead a scalar magnitude is expanded directly into eight base-65536 limbs
while multiplying by `T² <= 2^18` or `65536*T <= 2^25`. For each limb,
`full=(remaining & 65535)*factor+carry` is at most `2^41-1`; take its low
16 bits and carry its upper bits. Eight rounds drain the remaining scalar and
the product carry exactly. Overall `D <= 2^81` and
`|Nλ|, |Nω| <= 18*2^86 < 2^91`. Every partial sum has the same absolute-sum
bound, including before cancellation; 128 bits suffice throughout.

Magnitude addition uses `old+digit+carry <= 131071`. Subtraction uses signed64
`left-right-borrow` in `[-65536,65535]`, adds 65536 only for a negative result,
and passes a one-bit borrow. For opposite signs the kernel first compares
the complete magnitudes, then subtracts smaller from larger. Exact equality
sets both magnitude and sign to zero. Same-sign sums and all intermediate
values remain within the bounds above. There is no late reject path after
stores; these proved ranges make overflow impossible on a validated frame.

## Exact quantization without a wide division

For integer `k`, `k <= floor(N/D+1/2)` iff `2N >= (2k-1)D`. Search the greatest
such `k` in the deployment interval. Keep the minimum as a fallback even when
its predicate is false: this implements lower clipping. Upper clipping follows
when every tested predicate is true. Upper-midpoint bisection terminates within
9 comparisons for damping and 11 for rotation.

Signs are compared first logically; for equal negative signs, reverse the
magnitude comparison. The implementation can safely evaluate both magnitude
products before selection. The largest conservative threshold multiplier is
1537, below `2^11`. Both `2|N|` and `1537D` are below `2^92`. Streaming scaled
limb comparison therefore loses no high carry; a limb multiply-add is below
`2^27`. Comparing low to high while replacing the result only when the current
digits differ preserves the most significant differing digit. Exact ties
pass the predicate, implementing rounding toward positive infinity for both
positive and negative halves.

## Scope of native evidence

The independent fixture capsule supplies 15 valid frames and 23 rejected
frames. Twelve valid frames are candidates with 1,042 folded rows; three are
zero-write HOLD. The native checker calls f0 exactly 38 times and then compares
all candidate bytes with a physical-unit Fraction derivation. It retains raw
payload and both adjacent guard regions before and after every call. Separate
reference-only ratio probes are not counted as native coverage. No quality
labels, teacher rollouts, optimizer updates, adoption or RSI evidence are
created by this qualification.
