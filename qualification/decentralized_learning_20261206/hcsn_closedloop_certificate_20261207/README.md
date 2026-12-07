# HCSN finite40 closed-loop numerical certificate

All 12 retained original train sequences are covered: 3 parents, 8 cells × 28 state, 40 ticks, 480 network / 3840 cell steps. No fits, target arrays or fresh samples.

The mathematical reference uses exact stored FP32 anchors and real tanh/Bernoulli. It recomputes feedback from its own state. Full mass, escape, reset, rate-rounding and final readout defects are included. This is a finite numerical error certificate, not model-quality, unseen-data, infinite-horizon, continuum-PDE or PoUW proof.

- PROOF.zh-CN.md: complete derivation, invariant domain, true feedback, assumptions and results.
- source/: readable frozen main certificate, integer interval arithmetic, Fraction arithmetic check, independent all-trace replay and unchanged-method capture adapter.
- CERTIFICATE_RESULT.json: exact Q256 bounds; maximum half L1 state bound 1.1283273844258312e-5 and final readout error bound 0.0012584308122987225.
- INDEPENDENT_REPLAY_RESULT.json: all 3840 nominal controls, 3840 feedback control intervals, 3840 whole local residuals, 3840 rate perturbations, 7680 state updates and 12 readouts independently checked using Fraction plus 120-digit Decimal; no imports of the main checker.
- ARITHMETIC_CHECK.json: 65 higher-order Fraction transcendental enclosure comparisons and 48 rational corners. These fixed checks do not replace the analytic Taylor remainder proof.
- closedloop-evidence.tar.xz: full new source, anchors, 480-row network tape, exact commands, stdout/stderr, original tool receipts and pre-execution amendments.
- EVIDENCE_MEMBERS.json / MANIFEST.json: complete byte counts, SHA256 and readback closure.
- BASE_DEPENDENCY.json: exact dependency on the already-frozen native population archive.

## Replay

Use a new directory and first verify both archive SHA256 values against their manifests. Extract ../native_population_trace_20261207/complete-evidence.tar.xz and then closedloop-evidence.tar.xz into the same directory. They contain relative paths only. The second archive supplies new closedloop-* paths; the base supplies frozen inputs, native trace and prior Fraction residual bounds.

Inside that replay root, run with assertions enabled (never -O):

    python3 closedloop-certificate-v1/check_arithmetic.py
    python3 closedloop-certificate-v1/certificate.py replay-main-new
    python3 closedloop-independent-v1/independent_replay.py replay-independent-new

The two output directory names must not already exist. The independent replay intentionally verifies the retained closedloop-attempt01 tape and result bound to its SHA; it does not silently redirect to an unrelated output. Source/arithmetic work needs only Python standard library. Re-executing the original NumPy capture additionally needs its pinned NumPy 2.0.2 / SciPy 1.13.1 environment and a new capture output path; do not overwrite retained capture evidence.

Primary computation took 22.0239425 s; independent replay took 112.374273125 s on the recorded Mac runtime. These are qualification costs, not training speedups.

Native source and its tests remain unchanged from compiled codex-rs tree f1a5d29c2a0acb0e228fac4e8c5cd24ed13fe662. The native port, its 439/439 tests and root independent review are in the preceding native population candidate. Remote publication and local immutable commit identities are separate and recorded explicitly.
