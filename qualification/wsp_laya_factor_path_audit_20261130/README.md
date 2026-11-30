# Laya actual factor-path audit

The original adapter forward computes two linear operations, while the admission norm uses a merged matrix. This study asks a narrower, testable question: how much cancellation is present in each original factor path, and what can a norm constraint on the merged matrix actually certify?

`THEORY.md` derives an exact scalar error envelope including gradual underflow and gives a finite binary32 example with a zero merged adapter but factor output -4. The predeclared five controls cover that witness, exact path products, sign symmetry and finite-input admission.

`PROTOCOL.json` fixes both complete original adapter identities and all five stored factor pairs before running their new diagnostics. The parent stores no ACT adapter; no missing factor is invented. Private weight bytes are not published.

`factor_path.mjs` and `audit_originals.mjs` perform exact BigInt rational parameter arithmetic. `run_node.mjs` is an optional standalone reader for the two supplied original files. The actual V8 execution removes only ESM import/export syntax from the same pinned sources and reports its unavailable process CPU explicitly.

No GPU, encoder, hidden activation, gradient training, candidate parameter write or model-quality experiment is performed by this audit. A good or bad path diagnostic alone cannot explain the original end-to-end quality gap. The scalar arithmetic assumptions do not certify an unobserved CUDA/ROCm trace. The complete original checkpoint and forward comparison remain necessary.

At this source freeze, controls and actual parameter diagnostics have not run. Results will be separate files; failures are retained under their first attempt.
