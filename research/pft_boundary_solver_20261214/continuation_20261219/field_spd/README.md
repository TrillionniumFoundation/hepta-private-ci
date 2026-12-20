# Field-space SPD control bridge

This reference implementation connects the current Parameter Field Theory
Riccati action equation to a symmetric positive definite small system. It
accepts positive effort, positive semidefinite field curvature, and arbitrary
affine right-hand sides, including components outside the curvature range.
It is a NumPy reference, with no claim of native HIA execution.

For a field map `D = [D_1 ... D_s]`, each column owner contributes
`G_i = D_i @ D_i.T`. Factor the positive range of `sum(G_i) = U Λ U.T`:

```
R = U sqrt(Λ)
X = U / sqrt(Λ)
S = a I + R.T P R
dual = X solve(S, R.T q)
u_i = -D_i.T dual
```

The original action Hessian is `a I + D.T P D`. The implementation does not
construct it. The frequently used alternative `a I + P D D.T` is generally
nonsymmetric and cannot be passed directly to Cholesky.

Every RHS must pass both the original action gradient residual and a relative
action error bound. Rank truncation alone never establishes acceptance.
The residual is recomputed with the untruncated owner matrices. Bounds use
floating point arithmetic and are diagnostics, not rigorous interval bounds.
Riccati values use the implemented closed-loop policy, retaining affine
drift and covariance contributions. Nonfinite intermediate values are rejected.

## Verification

Requires Python 3 and NumPy. From this directory:

```
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -v test_field_spd.py
```

Nine tests include 27 dense-reference cases with three owner partitions,
singular curvature and action maps, a nonzero affine term in the curvature
nullspace, harmful rank truncation, noncommuting field matrices, complete
Bellman values with drift and noise, and overflow rejection.

`run_archive.py` additionally compares complete P/ell/constant/K/v arrays
against the fixed GPT-2 and Pythia-70M feature-adapter archives from
`hepta-papers` commit `9c214f2933d48e2bddb15534040437ea9d6b1990`.
It lifts each archived two-coordinate control basis to all 116 adapter
parameters and tests 1/2/4/8 column partitions over all ten stages. Inputs
remain in their original private repository; aggregate results and immutable
input identities may be published here.

This replay covers the archive's two fields, identity observation cost and
constant target. It does not qualify a four-field momentum controller, full
backbone training, novel corpus generalization, physical peer communication,
end-to-end speedup, or the retired Newton final evaluation.

## Actual frozen Colab result

The frozen bundle ran once through HeptaRuntime's Colab adapter on a CPU
runtime, Python 3.13.18 and NumPy 2.4.6. All nine tests passed. All 40 stage
solves (120 RHS) passed; maximum original relative gradient was
6.755913835676162e-16 and the maximum absolute deviation of complete stored
policy/value arrays was 2.6645352591003757e-15.

See [aggregate results](COLAB_AGGREGATE.json), [initial execution and resource
receipt](COLAB_RECEIPT_INITIAL.json), and [frozen protocol](PROTOCOL.md).
Execution stopped and the complete result artifact was read back with its
original hash. The initial whole-runtime release was refused because only
the dedicated kernel belongs to this task; the shared runtime is preserved.
Any subsequent kernel-only cleanup has its own receipt and does not alter
the numerical execution evidence. Payload times omit orchestration and
transport, and do not establish training speedup.
