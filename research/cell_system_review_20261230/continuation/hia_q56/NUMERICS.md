# Exact HIA Q56 multiplication and renewal affine step

## Scope and frozen correspondence

This slice implements three scalar functions for the local two-state Direct Stem
renewal profile, using HIA primitive v8 and only unsigned 64-bit values. The
corresponding Rust arithmetic is frozen at
`171347c04bf5f66552fad78733cb18a7f766913f742f060bdf981b55608061fc`
in `codex-rs/hepta-neuron/src/hcsn_renewal_math.rs`. The numerical state order is
`[boundary, ready] = [b, a]`; the driving probability channels are `[C, P, H]`.
Every scalar is a Q56 integer in the inclusive interval `[0, S]`, `S = 2^56`.

The three entry points return a single unsigned integer. An argument above `S`
returns `u64::MAX`, which is outside every valid result range. These modules do
not implement channel exponentiation, Poisson weights or the weighted state
accumulator. They do not export a complete flow, checkpoint, journal, model or
adaptive duration. No production adoption follows from preparation or validation.

| Entry point | Parameters | Exact result on the declared input domain | Core operations |
| --- | --- | --- | --- |
| `hcsn_renewal_mul_q56` | `x, y` | `floor(x*y/S)` | 24 |
| `hcsn_renewal_ready_q56` | `a, h` | `floor((2*(S-h)*a + S*S)/(3*S))` | 39 |
| `hcsn_renewal_boundary_q56` | `b, a, c, p, h` | `floor((16*S*b + (3*c+9*p)*S + 4*h*a)/(32*S))` | 52 |

All three are one-function, one-block programs. They fit the discovered independent
native refinement profile's limits of one unsigned scalar acyclic function, six
argument words and 64 operations. Actual checker outcomes remain separately
recorded; fitting these published limits alone is not a proof receipt.

## Full product represented by bounded limbs

Let `B = 2^28`, so `S = B^2`. Decompose each input exactly:

```
x = xh*B + xl,  xl = x & (B-1),  xh = x >> 28
y = yh*B + yl,  yl = y & (B-1),  yh = y >> 28
```

The inclusive endpoint `x = S` is handled without an exception: `xh = B`,
`xl = 0`. It is incorrect to mask the high limb to 28 bits. The implementation
does not mask it. Define

```
u = xl*yl
v = xl*yh + xh*yl
t = floor(u/B) + (v mod B)
q = xh*yh + floor(v/B) + floor(t/B)
r = (t mod B)*B + (u mod B)
```

Expanding `x*y` and separating the base-`B` digits gives the exact identity
`x*y = q*S + r`, with `0 <= r < S`. Hence `q = floor(x*y/S)` and `r` is its
complete 56-bit remainder. Nothing in this identity relies on floating point,
a sampling argument or wraparound multiplication of the complete product.

All intermediate operations fit u64 on the declared domain:

- `xl, yl <= B-1`, `xh, yh <= B`.
- `u < S`; each cross product is at most `B*(B-1)`.
- `v <= 2*B*(B-1) < 2^57`.
- `floor(u/B) <= B-2`, so `t <= 2*B-3 < 2^29`.
- The additions forming `q` are bounded by `S+2*B+1 < 2^57`; the exact product
  identity then sharpens the final bound to `q <= S`.
- `(t mod B)*B < S`, and adding `u mod B` produces `r < S`.

Every multiply in this construction has a true result below `2^64` on valid
inputs. The Core spells the operations `int.mul.wrap` and `int.add.wrap`, but
the result agrees with the corresponding unbounded integer operation throughout
this domain. On invalid inputs those operations have defined u64 wrap semantics;
the final domain check selects `u64::MAX`. Shift counts are fixed at 5, 28 or 56,
and the only integer division has a constant denominator of 3. Invalid inputs
cannot cause a division by zero or an out-of-range shift.

## Exact reduction of the wide affine numerators

For any nonnegative integers `A, Z` and positive integers `S, k`, write
`Z = q*S + r` with `0 <= r < S`. Then

```
floor((A*S + Z)/(k*S)) = floor((A + floor(Z/S))/k).
```

To see this, write `A+q = k*m+j`, `0 <= j < k`. The fraction added to `m` is
`(j+r/S)/k`, which lies in `[0,1)`. This identity permits division of a genuinely
wide numerator without truncating its product before the necessary carry.

For ready, compute the split product `(S-h)*a = q*S+r`. The result is

```
floor((S + 2*q + floor(2*r/S))/3).
```

`2*r < 2*S` fits u64; `floor(2*r/S)` is computed by shifting this exact product
right by 56. The sum is bounded by `3*S`, so it fits u64. This is exactly the
positive `i128` Rust formula, including its final rounding, on every declared
input. The result stays in `[0,S]`.

For boundary, compute `h*a = q*S+r`. The result is

```
floor((16*b + 3*c + 9*p + 4*q + floor(4*r/S))/32).
```

`4*r < 4*S` fits u64. By the complete-product identity,
`4*q + floor(4*r/S) = floor(4*h*a/S) <= 4*S`. The full scalar numerator is at
most `(16+3+9+4)*S = 32*S = 2^61`; every partial sum is nonnegative and within
this bound. Shifting the exact sum right by 5 therefore implements the original
division by `32*S` without changing rounding. Its result is also in `[0,S]`.

Both expressions read the same pre-step ready state. A caller must compute both
results from the original tuple before replacing that tuple. Feeding newly
updated ready into boundary would be a different map; these separate scalar
entries do not enforce caller sequencing themselves.

## Regression cases that require the low remainder

`prepare.py` includes endpoint, limb-boundary, state-corner, carry and invalid
domain cases, with 256 frozen cases for each function. In addition, it executes
4,096 deterministic random valid cases per module through a separate scalar
Core interpreter. The independent expected value uses the original unbounded
integer formula above, not the limb decomposition. On valid inputs the
interpreter also asserts that no arithmetic operation wraps.

Two explicit counterexamples rule out replacing a scaled product by a multiple
of its prematurely rounded value:

- Ready: `a=3, h=1`. The discarded remainder of `(S-1)*3` is `S-3` and its
  doubled carry is one. Dropping it changes the final integer ready value.
- Boundary: `b=0, a=1, c=10, p=0, h=S-1`. The low remainder contributes three
  after multiplication by four, changing `(30+3)/32` from zero to one.

These finite checks corroborate the algebra and generated Core. They are not a
native execution result, a formal whole-language compiler proof or an HCSN model
experiment. Native verification and actual calls must use the exact retained
Core, object, shared ELF, workload, context and checker receipts. All operation
keys remain fixed per intent; accepted or unknown work must be reconciled using
its original job identity.

## Remaining integration boundary

This proof closes the unsigned bounded multiplication and affine `P` map for the
declared local renewal profile. The frozen Rust full step additionally uses
signed channel formulas, a particular exponent approximation, capped Poisson
weights and a wide weighted accumulator. Their complete HIA translation must
preserve each intermediate rounding, cap, accumulated high precision state and
clock identity before whole-step equality can be claimed. The Rust continuous
flow error analysis is in `../persistent_hcsn/NUMERICS.md`; the present arithmetic
equivalence introduces zero additional error into the two affine formulas.
