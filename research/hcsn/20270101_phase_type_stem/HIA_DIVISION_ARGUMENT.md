# Positive binary64 division: arithmetic argument

This note concerns the authored integer long-division algorithm in `divide_positive64`. It does not claim a formal proof of the HIA compiler, native ABI, linker, hardware, or the canonical `pack64` implementation.

The accepted nonzero domain is finite binary64 values `0 < a <= b`; zero numerator returns positive zero. Invalid bit patterns, negative inputs, zero denominator, infinities, NaNs, and `a > b` return a quiet NaN sentinel. The Python probability adapter canonicalizes negative zero before calling the positive ABI.

## Normalization and bounded integers

Decode each operand into a normalized 53-bit integer significand `m` in `[2^52,2^53)` and an internal exponent `e`. Normal values have `e = exponent_field + 3073`. Subnormal values start at exponent 3074 and left-shift their nonzero fraction until the hidden-bit position is occupied, decrementing e each time. At most 52 shifts are required, and the complete finite-positive domain gives `3022 <= e <= 5119`.

If `m_a < m_b`, double `m_a` and decrement the ratio exponent by one. Otherwise leave it unchanged. The resulting real significand ratio `x` is in `[1,2)`, and its internal exponent is `4096 + e_a - e_b - adjustment`. In the accepted domain it lies in `[1998,4096]`; no unsigned exponent wrap is required.

## Long-division invariant

Set quotient `q_0=1` and remainder `r_0=m_a-m_b` after the optional numerator normalization. After k iterations,

`2^k * m_a = q_k * m_b + r_k`, with `0 <= r_k < m_b`.

One iteration doubles both q and r, subtracts the divisor and sets the next quotient bit exactly when the doubled remainder is at least the divisor. This preserves the invariant by elementary integer arithmetic. After exactly 55 iterations,

`q_55 = floor(x * 2^55)` and `0 <= r_55 < m_b`.

Every doubled remainder is below `2^54`; every quotient is below `2^56`. The implementation therefore stays well below the 64-bit integer limit. The speculative wrapped subtraction on the unselected branch is intentional; its result is discarded when the doubled remainder is smaller than the divisor.

## Rounding information

The 56 quotient bits comprise 53 target significand bits and three guard/round/sticky positions. If the final remainder is nonzero, OR the low quotient bit with one. This preserves precisely whether any omitted tail bit is nonzero. Passing the resulting significand and internal exponent to `pack64` supplies the information needed for nearest, ties-to-even rounding.

When a result is subnormal, `pack64` performs an additional right shift with jamming before rounding. Jamming combines all discarded nonzero information into the sticky position, including the original remainder indicator. Thus the arithmetic argument reduces division rounding to the independently pinned `pack64` contract, including underflow and exact ties.

## Evidence and limits

The retained control run checked 20,090 positive-division cases against hardware binary64 division, including the subnormal boundaries and randomly sampled complete finite-positive exponent range. These tests independently support the implementation but do not exhaust all operand pairs.

This scalar division result does not imply a uniform relative-error bound for an entire probability update when intermediate products underflow. The adapter rejects zero floating-point evidence; an exact-real positive but unrepresentably small evidence can therefore be rejected. The declared phase-model tests and stored emission ranges are separately qualified. A universal floating-point refinement proof remains outside this note.
