# HIA uniform-regime belief execution

This package implements the newly authored regime-redraw mechanism in actual
HIA x86-64 machine code. It adds a three-pass RQ16/RQ30 kernel, complete-model
admission and state binding, an independent integer reference, and a cold
process continuation. The local Python-hosted HIA service performs the
admission, direct encoding and owned-slot transport. It does not substitute a
Python numerical fallback for a native call.

## New qualification

The completed run at `2026-12-31T13:25:05.759007+00:00` produced:

| Check | Observed result |
|---|---|
| Newly owned native calls | 106: 105 main-process calls and 1 cold-process call |
| Raw kernel cases | 41 across K = 1, 2, 12, 64, including 17 rejects |
| Integer-reference differences | 0 |
| Rejected-call state changes | 0 |
| Frozen-model F64 comparison | 64 forward calls, two models with 32 observations each |
| Maximum absolute component error | 6.204850314106558e-08 |
| Maximum L1 error | 5.308319151935359e-07 |
| Maximum normalized mass deficit | 15 Q30 units; K = 12 bound is 23 |
| Fixed-sequence sign disagreements | 0 |
| Old model/config/runtime state | Three cases rejected before native invocation |
| Cold process | Rebuilt the identical image and continued the prior native state |

Source SHA256:
`2fc92207795454483acd47a00f98c1c401515359ba74adb6d7116136a26e1ec5`.
The 26,296-byte image SHA256 is
`d0287a3fe8045bd93b15839fce40674ebc1dc4cdcc2c7e1f58e370bc0cafeb04`.
The bound native runtime ID is
`d9af11bcdf21559ead1548d6d460ac202e5ead85b95929fa72a6db9583800dea`.

The original floating candidate is exactly the 181-F32 artifact with NPZ SHA256
`e4ec15b17cbf6d7bcb3faf75b98c696e8ce8c916ed06bd8762e12d278f21c4fd`;
the model ID is
`ee218ed3b6e446a3fbe01cb81e78d32b629785e012e0adfe596476fa07055630`.
Its 12 unit redraw weights and rho = 1/128 produce native rho_q16 = 512.
Every config field comes from the admitted full artifact. Its original 168-word
bank is checked by exact F32 digest. Unsupported readouts, priors or redraw
weights are refused instead of silently dropped during native conversion.

The 106 count includes owned calls only. Each of the two service installations
also runs its separate three-case build-admission workload; its evaluations and
cost ledgers are retained separately. No old 95-call qualification is inherited.
The 79.619-second run includes compilation, admission, journaling and two
processes; it is not a kernel throughput benchmark.

## Reproduce

From the repository root, generate source using the selected Hepta checkout:

```bash
python -B -m tools.hcsn.regime_belief_native_20261231.build_regime_q30 --hepta-root /path/to/Hepta --output /new/path/regime_q30.hepta
```

Use the bundled generated source for the frozen qualification, along with the
exact original candidate and zero-reset NPZs:

```bash
python -B -m tools.hcsn.regime_belief_native_20261231.qualify --hepta-root /path/to/Hepta --frozen /path/to/frozen --output /new/path/results --work /new/path/service
```

Results retain protocol, exact inputs, integer comparisons, F64 traces, complete
checkpoints, build/admission receipts, native call receipts, both native images
and lease-closure records. Reproducing the fixed traces adds no independent
scientific task samples. Model quality and retention use a separate task panel.

[The ABI and integer derivation](ABI_ZH.md) specify flooring order, global
normalization, overflow bounds and failure semantics. F64 log-state and Q30
state are separate numerical contracts. The qualification does not cover a
Rust MCP transport, whole native worker, ARM/NPU target, raw multimodal encoder,
Temporal eligibility or autonomous RSI. No production model was adopted.
