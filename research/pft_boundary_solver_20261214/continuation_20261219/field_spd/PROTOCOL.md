# Frozen field-space SPD archive replay

## Question

Does the D-range SPD implementation reproduce the full 116-parameter
quadratic control policy and value of the two existing PFT feature-adapter
archives, with unchanged data, dynamics, target, effort and noise terms?

## Inputs and comparisons

The source is `TrillionniumFoundation/hepta-papers` at
`9c214f2933d48e2bddb15534040437ea9d6b1990`. The cases are GPT-2/Alice/137
and Pythia-70M/Alice/137. Both contain five stages and two observed fields.
The archived protocol has `h=0.01`, `lambda=0.03` and target `[-0.1,-0.1]`.

The new payload preserves the exact binary64 array bytes. Each original
NPZ is bound by file size, Git blob and SHA256; each extracted array is bound
by dtype, shape and C-order byte SHA256. The complete JSON input and original
protocol hashes are in SOURCE_FREEZE.json. This is previously observed data,
not a newly held-out dataset.

Before comparing policies, check basis orthogonality and
`D_small @ B.T == h * J_next`. Compare all P, ell, constant, lifted K and
lifted v values against both the saved archive and an independent dense
116-dimensional Schur-complement recursion. Neither reference uses the new
Gram-range SPD factorization. Repeat with 1, 2, 4 and 8 owner column blocks.
These are local numeric partitions; no network-performance claim follows.

## Acceptance

- All nine source-bound numeric tests pass.
- Basis orthogonality and relative action-lift errors are at most `1e-10`.
- Every value/gain/offset comparison has max absolute and relative Frobenius
  error at most `1e-8`; shape mismatch is an error.
- Every RHS passes the original-gradient relative tolerance `1e-9` and the
  candidate-normalized action-error diagnostic tolerance `1e-7`.
- Every input, intermediate value and reported comparison is finite.

The solver defaults and all comparisons are fixed before cloud execution.
The local development run is retained as a development observation. The cloud
run confirms the frozen implementation on another runtime; it is not new
evidence of population generalization or algorithmic novelty.

## Execution and reporting

Use the authorized HeptaRuntime Colab CPU/standard route,
`legacy-600s-32m-v1`, with a 300-second code limit and artifact `result.json`.
The private self-contained bundle is 87,398 bytes; its exact SHA256 is
`d23fd11a7d06d27683f7b266e36b9107edffcb2f82db44974f3d14e28956ddcd`.
It needs NumPy, downloads no model and embeds no account credentials.

Retain provision, submit, execution, fetch and release identities and terminal
states. Unknown operations stay under their original identities. Report
numeric execution time separately from cloud orchestration, source review
and transfer. Single observations do not establish training speedup.

The generated bundle and raw private inputs stay private. Public output is
the new implementation, protocol, independent review, immutable input
identities and aggregate numeric result. The original Pythia-14M Newton final
evaluation is outside this experiment and is not replayed by it.
