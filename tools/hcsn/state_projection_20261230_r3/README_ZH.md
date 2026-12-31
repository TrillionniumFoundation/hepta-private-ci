# Fixed-parameter distribution-state projection

This directory contains the predeclared 12-case implementation of [the finite-state weak-error contract](../free_boundary_renewal_network_20261230_r2/STATE_APPROXIMATION_ZH.md). It is a finite-horizon approximation to the classical first-passage/reset/refractory process, not a new exact finite-dimensional closure.

- [PROTOCOL_ZH.md](PROTOCOL_ZH.md): exact rational inputs, domains, fixed gates, costs, partial-failure contract.
- [primitive.py](primitive.py): pinned integer Gaussian point reference with outward interval padding and Mills tails; independent declared first-passage domain.
- [model.py](model.py): killed-kernel projection, dyadic stochastic rows, true renewal reference and backward value recursion.
- [arith.py](arith.py): exact stored-chain audit, two weak-error bounds, forward/backward arithmetic controls.
- [qualify.py](qualify.py): the single fixed panel; no alternative grid or retry selection.
- [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json): immutable source/dependency hashes.

At source freeze, no matrix, Gaussian scientific evaluation, or panel has been run. Static syntax checks do not establish any numerical gate. The root reviewer must release the frozen sources before execution.

Run from the repository root only after review:

```sh
python -B -m tools.hcsn.state_projection_20261230_r3.qualify --output-directory /new/output/path --source-commit FULL_FROZEN_COMMIT
```

The external runner must enforce one CPU, one GiB and 240 seconds. Scientific acceptance in RESULTS.json is insufficient without the successful final EXECUTION_RECEIPT.json. Dense propagation, interval construction, exact integer verification, memory, and failures are all charged; no performance advantage is presumed.
