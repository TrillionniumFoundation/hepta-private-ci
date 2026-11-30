# Laya actual factor-path audit

The original adapter forward computes two linear operations, while the admission norm uses a merged matrix. This study asks a narrower, testable question: how much cancellation is present in each original factor path, and what can a norm constraint on the merged matrix actually certify?

`THEORY.md` derives an exact scalar error envelope including gradual underflow and gives a finite binary32 example with a zero merged adapter but factor output -4. The predeclared five controls cover that witness, exact path products, sign symmetry and finite-input admission.

`PROTOCOL.json` fixes both complete original adapter identities and all five stored factor pairs before running their new diagnostics. The parent stores no ACT adapter; no missing factor is invented. Private weight bytes are not published.

`factor_path.mjs` and `audit_originals.mjs` perform exact BigInt rational parameter arithmetic. `run_node.mjs` is an optional standalone reader for the two supplied original files. The actual V8 execution removes only ESM import/export syntax from the same pinned sources and reports its unavailable process CPU explicitly.

No GPU, encoder, hidden activation, gradient training, candidate parameter write or model-quality experiment is performed by this audit. A good or bad path diagnostic alone cannot explain the original end-to-end quality gap. The scalar arithmetic assumptions do not certify an unobserved CUDA/ROCm trace. The complete original checkpoint and forward comparison remain necessary.

At this source freeze, controls and actual parameter diagnostics have not run. Results will be separate files; failures are retained under their first attempt.

## First completed execution

The five manufactured controls passed on their first evaluation (3 ms wall at integer-millisecond resolution). The zero-map witness produced -4 for every declared scalar operation order and fused/unfused variant, while each merged zero matrix produced 0.

The actual two original adapters then passed all complete input and layout checks on their first read-only diagnostic (280 ms wall). All 4,692 stored F32 factor words were parsed; the five present factor pairs used 13,952 exact scalar products across 7,808 effective coordinates. Process CPU was unavailable in V8 and is null, not zero.

The current scorer.1 aggregate path amplification is approximately 1.110833, compared with 1.263914 for the parent. Their maximum finite coordinate ratios are much larger (about 5,899.8 and 1,644.3), which can reflect small effective coordinate denominators. These relative coordinate values alone are not measured absolute numerical errors. No coordinate has an exactly zero effective value with a nonzero absolute path in these actual factor pairs. Each present rank-one pair has exact aggregate ratio one.

The exact rational results, decimal display summary, original first-attempt control record, and independent static review are retained separately. No original model forward, training step, parameter change or quality evaluation took place.
