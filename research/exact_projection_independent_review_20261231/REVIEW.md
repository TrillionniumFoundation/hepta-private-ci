# Independent read-only review: exact integer state to Q30 query

Reviewed `exact_integer_projection_20261231/build.py`, `raw.py`, and their generated HIA text. No source was edited, no native invocation was made, and no scientific sample was evaluated by this review. The generated text was compared with `build.source()` and matched. The precise inspected source digests are retained in `REVIEW.json`.

The arithmetic and buffer argument below found no defect in the reviewed revision. It is conditional on the established HIA primitive semantics and the host providing separate immutable input and mutable output buffers. It does not replace compiler/runtime qualification or establish a hardware fault model.

## Integer invariants

Write B=2^32, N=2K, and A=L+1. The admitted dimensions give 2≤N≤128 and 2≤L≤1023. Every legal input mass is positive and less than B^L. Their total M therefore satisfies 0<M<128 B^L<B^(L+1). An extra limb is sufficient for the entire exact sum. Sequential addition has limb temporary `mass_word + total_word + carry` at most 2B−1, so its u64 temporary cannot overflow and the outgoing carry is at most one. The extra top limb remains at most 127 over all 128 components.

For each component, the initial remainder is m_j<M because there are at least two positive masses. After t rounds, the invariant is

    q_t = floor(2^t m_j / M),
    r_t = 2^t m_j - q_t M,  0≤r_t<M.

Doubling the remainder fits A limbs because 2r_t<2M<256 B^L<B^(L+1). Hence the discarded carry after shifting all A limbs is provably zero. Per-limb doubling is at most 2B−1, again within u64. The comparison scans from the most significant limb downward; equality of every limb correctly takes the subtraction branch. Subtraction is performed exactly when the doubled remainder is at least M.

For one subtraction limb, `d=B+r_word-total_word-borrow` lies in [0,2B−1]. Storing its low 32 bits and setting `borrow=1-(d>>32)` produces the ordinary base-B subtraction. The final borrow is zero because the full minuend was first compared against M. Thus each round preserves the invariant. After exactly 30 rounds the output is `floor(2^30 m_j/M)`, with q_j<2^30. No quotient operation is hidden in the generated native algorithm.

The raw reference uses a separate Python integer division formula. With N positive masses, the sum of q_j satisfies `2^30-N < sum(q_j) ≤ 2^30`, because each flooring residual is less than one. This is exactly the strict support check in `parse_output`; zero individual projected components are allowed. Those zeros are query-rounding losses, not loss of the original EIS1 integer state. Reusing Q30 output as recurrent belief would require a separate justification and is not covered by this review.

## Admission, writes, and addresses

Both buffers must have at least 16 bytes before any header word is read. Header magic, K, L, cursor equality, dimension bounds, and exact lengths are checked before component scanning. Every mass is scanned for at least one nonzero limb before the first mutable store. Thus both declared failures (10 for layout/header, 12 for a zero component including a late component) precede every output write. The u32 cursor is read and compared without incrementing it; 0xffffffff is admissible.

The maximum input length is `16+8*64*1023=523792` bytes. The maximum output length is `16+8*64+8*(1023+1)=8720` bytes. These calculations fit even 32-bit usize. Let `tp=16+4N` and `rp=tp+4A`. Quotients occupy [16,tp); total scratch [tp,rp); remainder scratch [rp,rp+4A). All load/store helpers touch exactly four bytes.

Input component/limb loops require j<N and i<L, giving their final byte at most `16+4NL-1`. Total and remainder operations use indices below A, including the explicit top index L=A−1. Comparison subtracts one from its index only after testing it positive. Quotient stores require j<N. Final scratch clearing uses fewer than 2A words from tp, ending exactly at `output_length-1`. The scratch regions and quotient region do not overlap, and the final success path clears both scratch regions without changing the header. Under the stated typed buffer and primitive-arithmetic assumptions, there is no later bounds trap or arithmetic overflow after the first write.

## Scope

`pack_input` deliberately permits a zero component to construct negative test fixtures; successful native admission rejects it with code 12. `parse_input` is a layout decoder rather than a full positivity validator. This division of roles is consistent with `reference` and the generated kernel. The review is source-level reasoning only. Actual native outputs, atomic failures, compiler isolation, and maximum-size execution still require their separately retained qualification evidence.
