# Signed Q32 plasticity primitive

This experiment isolates the arithmetic used by
`codex-rs/hepta-types/src/fixed.rs::FixedQ32::checked_mul_toward_zero`
and `codex-rs/hepta-plasticity/src/generator_v3.rs` at source revision
`26eb2d635916be55600fdd1c47cc4d07d24e2805`. The arithmetic profile is
`fixed-q32-toward-zero-v1`, distinct from Q32 nearest-even, neuron Q24
nearest-even, and MemoryCell Q12 arithmetic.

## Interface and evaluation order

Both exports use signed `i64` scalar arguments and result, HIA primitive v6,
and the `trap` effect. Let `S = 2^32`, `MIN = -2^63`, `MAX = 2^63 - 1`.

- `q32_mul(a,b)` computes the mathematical integer
  `trunc_toward_zero(a*b/S)`. It traps `overflow` exactly when that integer
  lies outside `[MIN,MAX]`.
- `plasticity_delta(e,m,eta,scale,lo,hi)` evaluates
  `q32_mul(q32_mul(q32_mul(e,m),eta),scale)` in that order. Any intermediate
  overflow traps immediately, even when a later factor is zero. After all
  three products succeed, `lo > hi` traps `bounds`; otherwise the output is
  `min(max(delta,lo),hi)`. The Rust `InvalidRange` error maps to `bounds`.

Arguments are raw fixed-point integers. Every signed-i64 bit pattern is in
the arithmetic domain. The enclosing generator applies further admissibility
rules, including its positive scale policy; those rules are outside this
export. Reordering factors, fusing products, saturating intermediates, or
checking an inverted clamp before multiplication changes this contract.

## All-input arithmetic derivation

Casting a signed input to wrapping `u64` preserves its two's-complement
bits. For a negative input, subtracting those bits from zero modulo `2^64`
gives its magnitude, including `abs(MIN) = 2^63`. Thus the unsigned
magnitudes `A,B` lie in `[0,2^63]` without a signed absolute-value overflow.

Write `A = a1*S + a0` and `B = b1*S + b0`, with
`0 <= a0,b0 < S` and `0 <= a1,b1 <= 2^31`. Define
`p00=a0*b0`, `p01=a0*b1`, `p10=a1*b0`, `p11=a1*b1`. Then

```text
L = (p01 mod S) + (p10 mod S) + floor(p00/S)
H = p11 + floor(p01/S) + floor(p10/S) + floor(L/S)
Q = H*S + (L mod S) = floor(A*B/S).
```

All limb arithmetic before forming `Q` fits `u64`: `p00 < 2^64`,
`p01,p10 < 2^63`, `p11 <= 2^62`, `L < 3*S`, and
`H <= 2^62 + 2^32 < 2^64`. Nonnegative partial sums fit whenever their
listed total fits. Remainder divisors are the nonzero `S`; all shifts are
32 on `u64`. Thus none of these checked operations can trap for valid
signed-i64 inputs.

The sign is the exclusive-or of the input signs. Its allowed magnitude is
`C=2^63` for a negative result and `C=2^63-1` otherwise. The kernel first
requires `H <= floor(C/S)` before shifting or adding. If this fails,
`Q>C` necessarily. If it succeeds, `H*S+(L mod S) <= 2^63+S-1 < 2^64`,
so forming `Q` is safe; the following `Q<=C` guard is exact. The second
guard is needed for negative magnitudes with high limb `2^31` and nonzero
low limb.

Finally, `Q` is negated using wrapping unsigned subtraction and converted
to `i64`, or converted directly for a nonnegative result. Magnitude zero
returns zero even when the sign flag is negative. This is exactly signed
division toward zero, including negative subquantum products and `MIN`.
Applying this result three times in program order proves the scalar delta
formula and its overflow precedence. The final comparisons implement the
inclusive clamp after rejecting inverted bounds.

This derivation is conditional on the documented HIA primitive semantics.
It is an arithmetic refinement argument, not a machine-checked proof of
the HIA parser, compiler, calling convention, generated machine code, or
hardware. Finite native runs cannot establish that latter all-input claim.

## Reproducible qualification inputs

Run from the repository root, choosing a new output directory:

```bash
python3 tools/cells/hia_plasticity_q32_20261226/prepare.py --out /tmp/hepta-q32-rebuilt
```

The selected output directory must not already exist. Compare the rebuilt
files with the checked-in `frozen/` files without overwriting those inputs.
The preparation script uses arbitrary-precision integer arithmetic for its
oracle and a separate bounded-limb transcription. It freezes at most 512
workload cases, labels, expected trap classes, source hashes, and fixed RNG
seed. Cases cover signed endpoints, the asymmetric overflow boundary,
negative subquantum rounding, all factor signs, inverted and singleton
bounds, all three overflow stages, and overflow before a later zero.

For `e=S+1,m=S/2,eta=2*S,scale=S`, sequential arithmetic returns `S`,
whereas a fused expression or applying `eta` before `m` returns `S+1`.
The negative witness is also frozen. These examples prohibit a tempting
but incorrect algebraic simplification.

The workload expects returned integers or trap status; its companion
protocol records precise oracle trap classes because native process abort
status alone does not identify a trap cause. Native qualification must bind
the exact assembly, admitted Core, workload, compiler/profile, and executed
image and report its actual observed results separately. Preparation itself
does not compile or execute HIA. This experiment supplies no evidence of
runtime integration, candidate adoption, training improvement, speedup,
biological realism, or recursive self-improvement.

## Independent native execution

`qualify_native.py` accepts `--image`, `--expected-sha256`, `--workload`,
and a new JSON report path through `--out`. Supply the actual retained HIA
shared image and its verified hash. It requires Linux x86-64 and an ELF64
little-endian shared object, copies the hash-checked bytes into a sealed
memfd, and declares the two exact signed-i64 ctypes signatures.

The qualifier first reconstructs every frozen expectation with the integer
oracle. A bounded child checks all returning cases and 10,000 additional
oracle-confirmed legal calls, using seed `2026122601`. Those calls exercise
full-range values multiplied by Q32-small values and put the large factor
in each of the four positions of the delta expression. Each expected trap
gets its own child with core dumps disabled; only SIGABRT after export
invocation is accepted. Loader errors, normal returns, other signals and
timeouts fail qualification. The retained report separates oracle trap
classes from that coarser native observation, binds the qualifier and
oracle source hashes, and records a returned-call trace digest and ranges.
These tests remain finite execution evidence under the host loader and
libc assumptions, with no performance or all-input machine proof claim.
