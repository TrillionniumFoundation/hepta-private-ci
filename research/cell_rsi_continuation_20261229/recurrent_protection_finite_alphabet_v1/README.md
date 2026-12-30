# Finite-alphabet recurrent head protection: bounded reference v1

This directory contains a new exact-real theorem, exact rational witnesses,
independent numerical checks, and a source-scope correction. It does not modify
the frozen constant-input `recurrent_protection_v1` experiment.

- `DERIVATION_ZH.md`: actual one-layer HCSN state/output mapping; minimal common
  reachable space; arbitrary-word necessity/sufficiency and editing capacity.
- `reference.py`: bounded Fraction implementation for explicitly supplied
  rational affine maps, with immutable inputs, exact rank, and post-token
  `C_u A_u V` protection.
- `witnesses.py`: a stable mixed-sequence counterexample, a nonzero protected
  edit, a singular indexing example, and symbol-specific feature maps.
- `NEAR_INTEGRAL_SCOPE_ZH.md`: analytic near-branch error, including the
  binary64 `1/6` literal; actual realizable scalar parameters on both sides of
  the threshold; correction of the ODE/source equivalence scope.
- `upstream_snapshot/`: byte-exact source dependencies pinned to 7fe, retained
  for source verification. The Torch model is not imported by this stage.
- `PROTOCOL.json`: predeclared checks, bounds, and excluded claims.
- `SOURCE_FREEZE_V2.json`: final source identities used by the fresh runner.
- `history/`: the original 15-test source and result identity, preserved after
  independent review found forgeable cached-space metadata. The repaired
  assessment recomputes the space from validated system data.

Run from the repository or containing workspace root, with a new output path:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python3 -B -m research.cell_rsi_continuation_20261229.recurrent_protection_finite_alphabet_v1.qualify \
  --output research/cell_rsi_continuation_20261229/recurrent_protection_finite_alphabet_v1/evidence/FRESH_RUN
```

The repaired stage requires NumPy and SciPy; it contains 17 tests and requires zero
skips. A completed run must retain its full log, source hashes before/after,
runtime versions, actual process cost, and exact fixture results. A new run
must not overwrite an earlier result or inherit another experiment's test
count. No cloud resource or previous cloud request is started by the runner.

Fraction arithmetic proves the stated finite closure for the supplied rational
operators. It does not make transcendental HCSN coefficients exact, nor does
it account for rounding at every Torch state/output operation. Actual mixed
input HCSN parity, floating-point all-time bounds, production ownership,
rollback, and task-level learning gains remain separate work.
