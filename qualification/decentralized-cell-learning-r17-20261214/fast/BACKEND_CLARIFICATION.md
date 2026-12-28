# Conditional backend qualification

This clarification is frozen before fast-engine implementation or timing and
supplements, without replacing, PROTOCOL.md.

Engine A is the primary result. It uses bounded int64 products and Python
integers, with no floating-point backend assumption in certificate acceptance.
The floating candidate may still be produced by the inherited RLS/solve, since
its error is measured by the exact residual rather than trusted as truth.

Engine B is conditional. A binary64 matrix product is eligible only when the
integer sum-of-absolute-products bound is at most 2^53. Exactness then follows
for ordinary per-dot-product multiplication/addition or fused multiply-add,
in any accumulation order, because every product and every partial sum is an
integer of magnitude at most 2^53. This does not prove exactness of arbitrary
algebraic reorganizations across dot products, including Strassen-like matrix
algorithms, or of reduced-precision internal kernels. Those implementations
are outside Engine B's qualification. No claim that a generic BLAS standard
guarantees this exactness is made. NumPy/BLAS/CPU metadata and observed branch
counts are recorded. Numerical comparisons test this backend instance; they
cannot prove that all possible backends satisfy this assumption.

The decision predicate itself remains exact integer arithmetic in both
engines. Backend B never replaces the unconditional Engine A result.
