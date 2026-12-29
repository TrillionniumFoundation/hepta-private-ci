# Directly programmed HCSN stem and cumulative role fields

This research component constructs actual weights on CPU from explicit numerical
knowledge. It combines the repository's input-conditioned HCSN renewal equations,
physical elapsed time, a separate positive low-pass memory bank, and eleven role
readouts. It does not train an encoder or import a pretrained language model.

The qualified construction has 1,144 stored readout coefficients, four two-state
renewal channels and twelve memory states. Inputs are the five supplied numbers
`risk`, `evidence`, `progress`, `uncertainty`, `budget`, plus elapsed seconds.
They are not inferred from raw text, images, audio, or a screen. These numerical
heads are a stem component; their role names do not establish general skills.

## Actual components

| File | Function |
|---|---|
| `dynamics.py` | Original Call/Put/Hit functions and exact frozen-input renewal propagation |
| `model.py` | Explicit initial weights, role-specific execution, model/state identity, split and recovery |
| `field_edit.py` | CPU equality-constrained parameter field with a fixed ancestor and an SPD graph metric |
| `editing.py` | Shared base plus role deltas, protected role operators and isolated candidate adoption |
| `native.py` | Actual HIA Core v9 to native x86-64 renewal, low-pass and signed Q24 readout kernels |
| `export_cell.py` | Existing native-population JSON and a separately identified constructor description |
| `protocol.py` | Fixed known rule, 18 historical-risk tasks, 9 new-rule tasks and numerical budgets |
| `qualify.py` | Construct, edit, evaluate, export and save actual model/cell/split artifacts |
| `gpu_qualify.py` | Independent full forward implementation on a CUDA/ROCm GPU, inference only |

The source dynamics are pinned to `hepta-private-ci@4d328bcbf01400e869a8cb0206411a577e471ec0`.
The HIA qualification uses `Hepta@11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc`.
The compiler emits machine code directly; GNU ld links the object. The host still
computes analytic channels, exponentials, coefficients, validation and FFI. A
qualified native numerical kernel is not an entirely HIA-native model runtime.

## Reproduction

CPU construction requires Python, NumPy and SciPy. The recorded environment uses
Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0. The GPU script is optional and uses
the target machine's PyTorch installation. No optimizer or backward pass is used.

From the repository root, choose a new output directory:

```bash
OPENBLAS_NUM_THREADS=1 python -m tools.hcsn.stem_cell_20261229.qualify \
  --output /tmp/hcsn-stem-qualification \
  --hepta-source /path/to/pinned/Hepta
```

Omit `--hepta-source` for CPU construction only. Save the produced `gpu-input.json`
unchanged, then execute on a GPU host:

```bash
python tools/hcsn/stem_cell_20261229/gpu_qualify.py --device 0 \
  < /tmp/hcsn-stem-qualification/gpu-input.json > /tmp/hcsn-gpu-result.json
```

`--validate-only` checks the input without importing Torch. Its output explicitly
says that GPU execution has not occurred. GPU numerical parity is separate from
matching the new target rule: the unedited parent deliberately fails that rule.

Independent tests cover an adaptive ODE reference, physical-time composition,
real history-dependent actions, intervention failures, cold recovery, state
isolation, cumulative constraints, candidate identity, concurrent adoption and
the existing cell-head integer contract. The native CLI qualification additionally
checks 15,504 state components against an independent arbitrary-precision integer
reference. Test results and raw execution traces are recorded with the research
delivery; a supplied test file is not by itself an executed result.

## The direct edit

The known instruction is explicit: double the uncertainty coefficient of the
`OBSERVE` score in `Decision` and `ActionProposal` from 1 to 2. Coordinate-basis
constraints write that operator; task outcomes never enter the solver. The other
nine roles' complete affine operators are protected. Actual saved weights, rather
than a symbolic delta alone, are used for forward evaluation and export.

The finite qualification changes the nine new-rule outcomes from `ACT` to
`OBSERVE` and retains all eighteen historical-risk outcomes. Individually zeroing
the `ready_0` or `memory_0_2` readout coefficient lowers historical task success to
9/18. These interventions establish use of those two channels on these tasks;
they do not establish an advantage for every state, timescale or large backbone.

## Boundaries of the delivered runtime

`differentiate` executes only the selected role. Eleven role snapshots and seven
independently scoped state splits are saved. Production `CellRoleKernelV1`, its
sealed kernel membership, journal and state-migration rules are not replaced.

The exported Population consumes 26 features through the existing identity
encoder and computes four action logits, one value and a nonnegative uncertainty.
The existing Rust consumer's abstention threshold is distinct from this source
model's budget/action policy. Export or numerical replay does not install an
HCSN provider in Agentd or dispatch an external device action.

The field's remaining nullity after every role operator is fixed is a base/delta
gauge freedom, not additional task capacity. The edited rule was supplied by the
author; the finite acceptance loop does not demonstrate autonomous discovery or
recursive improvement of the improver. See the accompanying audit for inherited
research results, conditional theory, production integration requirements and
remaining foundation-model/RSI blockers.
