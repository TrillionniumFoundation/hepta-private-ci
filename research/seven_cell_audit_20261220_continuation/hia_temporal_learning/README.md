# Smooth temporal learning: derivative fixture

**Pre-execution status:** mathematics and fixture source are prepared. No fixture
has been run by this author before root publication. The existing HIA temporal
kernel and all earlier experimental sources/results remain unchanged.

This module supplies exact real-arithmetic Jacobians for unrounded backward
Euler, a discrete adjoint, and a smooth stable-box parameter map. Its numerical
checker compares those formulas against fixed float64 centered differences.
It does not differentiate through parameter quantization, Q24 state rounding,
or clipping, and it performs no optimizer update or training experiment.

## Files

| File | Responsibility |
| --- | --- |
| `MATH_CONTRACT_ZH.md` | Derivation, adjoint, stability/projection conditions, deployment error, identifiability and next stages |
| `protocol.json` | All mathematical inputs, perturbation sizes, primary tolerance and planned function-call counts |
| `reference_jacobian.py` | Unrounded forward, local derivatives, reverse adjoint and bounded continuous parameter map |
| `verify_jacobian.py` | External source-pin gate, fixed derivative checks and write-once evidence |
| `README.md` | Execution and interpretation contract |

## Publication gate and execution

Root first publishes all five files and verifies their commit. Copy them into a
frozen source directory. Store an external manifest whose `files` keys are exactly
the five basenames above, with this structure:

```json
{
  "publication_commit": "VERIFIED_40_HEX_COMMIT",
  "files": {
    "reference_jacobian.py": {"sha256": "FILE_SHA256", "bytes": 0},
    "verify_jacobian.py": {"sha256": "FILE_SHA256", "bytes": 0},
    "protocol.json": {"sha256": "FILE_SHA256", "bytes": 0},
    "MATH_CONTRACT_ZH.md": {"sha256": "FILE_SHA256", "bytes": 0},
    "README.md": {"sha256": "FILE_SHA256", "bytes": 0}
  }
}
```

The displayed values are schema placeholders, not a usable manifest. Root
independently records the completed manifest's SHA256, then runs:

```bash
python -B /ABSOLUTE/FROZEN_SOURCE/verify_jacobian.py \
  --manifest /ABSOLUTE/SOURCE_MANIFEST.json \
  --source-pin EXTERNALLY_RECORDED_MANIFEST_SHA256 \
  --output /tmp/hepta-cell-continuation-1d6dbe589671/hia_temporal_learning_result_v1
```

The checker verifies source bytes before importing the reference module and
again before the result. The publication commit is an operator-verified
reference; the checker itself does not fetch GitHub. The output must be fresh
and outside the source directory. Exceptions preserve a failure receipt and
measured partial call counters without automatic retry.

## Fixed numerical coverage

The 45 one-step points differentiate two initial-state coordinates and four
physical parameters. The first 12-step trajectory differentiates two initial
coordinates and 48 per-step parameters. The second differentiates two initial
coordinates and four shared raw parameters after the bounded map. Shared
gradients are accumulated through every time step. Zero-time steps remain in
the trajectory and retain their state-loss contributions.

All three perturbation sizes are saved. Only the predeclared `2^-16` relative
step determines derivative acceptance; the checker does not pick the best
observed step. A complete run checks 596 scalar derivative entries at that
primary step, organized into 47 blocks.

Planned successful calls are 5,721 double BE forwards, 5,745 resolvent
constructions, 45 local linearizations, 2 adjoints with 24 reverse steps,
338 rollouts/objective evaluations and 37 bounded maps. These are reference
function counters, not hardware instruction or dense-MAC measurements. The
checker makes zero HIA kernel calls and zero optimizer updates.

## Evidence and limits

The output preserves all five sources, the external manifest, argv/UTC/runtime
versions, the complete one-step Jacobians, all three finite differences, both
saved trajectories/adjoints, measured counters and a complete artifact index.
The internal CPU/wall clocks begin before source validation and exclude Python
startup and final manifest persistence; the external launcher receipt supplies
those boundaries.

A passing derivative fixture would qualify the smooth reference implementation.
It would not establish identification, prediction quality, retention, native
backward/update correctness, or RSI. The quantized deployment objective and the
continuous shadow objective remain separate. Before expanding trainable drive,
the next identification study should address its confounding with lambda and
omega and include the ordinary analytic/least-squares control described in the
mathematical contract.
