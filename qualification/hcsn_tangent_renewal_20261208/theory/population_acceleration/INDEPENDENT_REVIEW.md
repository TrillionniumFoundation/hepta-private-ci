# Independent review of the compiled helper candidate

The root reviewer read `kernels.c`, `compiled_kernels.py`, the frozen reference
Bernoulli/reset helpers and the batched Thomas implementation. No original
scientific source was changed. This review found no blocking discrepancy within
the declared validated-grid, contiguous-float64 bridge contract.

## Formula and memory-layout checks

- The strict small-argument branch, both inclusive large-argument branches and
  ordinary branch have the same predicates as the reference. The polynomial
  derivative and the negative-argument transformation were differentiated
  independently.
- Reset normalization uses the same shifted Gaussian weights. Its derivative
  subtracts the probability-weighted score mean and multiplies by the derivative
  of the physical reset location in moving coordinates. Scalar summation may
  differ from NumPy's reduction order, as the candidate documentation states.
- Flattening the leading batch/population dimensions leaves each final spatial
  axis contiguous. Lower/upper swapping therefore represents the transpose
  matrix correctly. The solve bridge rejects fewer than two cells and
  inconsistent band/RHS shapes before entering C.
- Thomas elimination checks every pivot for finite positivity. The C temporary
  array is private to each call and reused sequentially across rows; all entries
  needed by a row are initialized before use. The kernels introduce no threads,
  fast-math or FMA contraction. The original full-step finite/nonnegative state
  checks still run around these helpers.
- Candidate imports are separate module instances. Source identities are
  checked before substitution, and the original module objects and files are
  not modified. An execution using this candidate must report both the frozen
  reference identities and these additional compiled-source identities.

This is a research Python bridge over native kernels, not a standalone safe C
ABI accepting arbitrary external buffers. The implementation uses `resource`
and POSIX compiler flags; native Windows support is not established.

## Separate numerical checks

The reviewer compiled a fresh library outside the repository and used fixed
synthetic seed 619217. These checks are separate from the author's original
whole-chain validation and timing. No dataset, label, optimizer or fit was
accessed.

Six nonsymmetric seven-state systems, stored with shape `[2,3,7]`, were solved
in both forward and transpose directions. Dense LAPACK solutions, both linear
residuals, and the adjoint pairing each differed by at most
`4.45e-16`. This directly checks the nontrivial transpose and leading-dimension
mapping rather than relying only on diagonal or symmetric matrices.

For four different physical boundaries and a random joint perturbation, the
reset distribution sum differed from one by `2.23e-16`, the derivative summed
to at most `8.89e-16`, and the independent directional finite difference of a
weighted reset objective differed from the analytic derivative by `3.55e-9`.
All prespecified review tolerances passed. The full record and exact source,
protocol and native-library identities are in `INDEPENDENT_REVIEW.json`.

Compilation consumed about 0.153 child CPU seconds; the complete small review
calculation took about 0.156 wall seconds after imports. These are review costs,
not training results. The author's `3.6438` ratio remains a complete synthetic
forward/reverse measurement. Neither this review nor that ratio establishes a
new audio accuracy result or a total training-time advantage.
