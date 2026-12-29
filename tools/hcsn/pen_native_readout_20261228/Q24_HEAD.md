# Exact Pen moments to a research CellHead

This optional numerical adapter is inert. It neither admits a job nor calls an agent,
activates a head, writes a registry, edits topology or grants permissions. Its
outputs are inputs for the stateless native reference. The action slots hold
ten synthetic digit indicators. No operator action is learned or dispatched.
The value row is zero and the uncertainty row is one with a zero threshold,
so every valid output abstains.

The caller independently retains the contract, input/source IDs, disjoint row
assignments, objective and expected count. An authenticated owner and separate
evaluation would be needed for any later use. Never infer any of these from an
untrusted moment record. The adapter checks numerical consistency only.

## Interface

1. Construct `contract(feature_pin, kernel_pin)` with the 64-character lowercase
   SHA-256 of the frozen HCSNPD01 basis prefix and of the fixed feature kernel.
   These identify the supplied Q24 coordinates alongside the identity encoder.
   The encoder generation stays at 1 in this profile.
2. For in-range features exactly representable as signed Q24, assign unique rows
   with a one-hot Q24 target, each with weight 1. Pass the shards to the original
   `codex-hepta-neuron` example `head_contract_merge`. Pin its six semantic hashes
   and canonical action order separately. The owner CLI limits still apply.
3. Compare `read_moments(record, expected, count)` with an independent direct sum.
   When available, `pgx_moments(body, exact_ridge)` converts the PGX1 upper triangle
   and feature-major RHS to the same full row-major Gram and action-major RHS.
   It uses the checked internal PGX1 parser. Requalify when that dependency
   changes. This conversion alone cannot recover sample identity or authorization.
4. `candidate(cell_id, record, expected, count)` returns the five numerical head
   fields accepted by the native population reference. The complete population,
   stable context, request pin and external provenance remain caller concerns.
   Verify bounded outputs on the intended input domain before any use.

The objective is squared error plus unit ridge on weights only, with an
unregularized intercept and a zero prior. For Q = 2^24, augmented Q24 rows Z,
one-hot Q24 targets Y and J = diag(1,...,1,0), solve
`(Z'Z + Q²J) W = Q Z'Y` by fraction-free elimination in Python integers.
Nonempty rows make the matrix positive definite. Back substitution checks the
exact integer residual. Round once to Q24 by nearest, ties to even. This
computes the rounded real optimum. No discrete optimality or task improvement
is certified. This is a fixed readout, with no backpropagation handoff,
online learning or neuron split.

Run synthetic tests from a checkout containing these files.

```sh
python3 -BO -m unittest tools.hcsn.pen_native_readout_20261228.test_q24_head
```

The optional PGX1 test needs the neighboring exact_ridge module plus NumPy.
All other tests use only the Python standard library.
