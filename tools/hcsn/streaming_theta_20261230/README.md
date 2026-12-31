# Streaming theta memory: isolated functional candidate

The candidate replaces the fixed positive memory bank's dense time matrix
with its exact ZOH recurrence in real arithmetic. **49 CPU checks passed**
on the first execution, including comparisons with the unchanged upstream
Torch method, five input gradients, two finite-difference gradchecks and
chunk continuation. The original model remains unchanged and this candidate
is not installed into a production Cell owner.

## Implementation and actual verification

`streaming_memory(drive, initial, rates, weights, dt)` accepts finite F64
`[B,T,W]` drives, `[B,W,M]` initial state, `[M]` rates/readout weights, and a
scalar or `[T]` duration. It returns all endpoint outputs `[B,T,W]` and the
final **unweighted** mode state `[B,W,M]`. Rates and durations are positive;
readout coefficients are finite. The implementation preserves autograd and
does not mutate its inputs.

| Check group | Executed cases | Outcome |
| --- | ---: | --- |
| Frozen upstream scalar-dt values and all input gradients | 15 | Passed |
| Nonuniform-dt independent all-history matrix and gradients | 3 | Passed |
| Two-chunk outputs, final state and all gradients | 6 | Passed |
| Independent finite-difference gradchecks | 2 | Passed |
| Original source-pinned 111-mode theta bank | 9 | Passed |
| Original bank split/chunk continuation | 6 | Passed |
| Invalid shape, empty, nonfinite and duration/rate rejection | 8 | Passed |

There were 78 output/final-state tensor comparisons and 120 gradient-tensor
comparisons. The gradient inputs are drive, initial state, rates, readout
weights and duration. Maximum observed absolute differences were
`6.536993168992922e-13` for values and `3.637978807091713e-12` for gradients.
The largest error/budget ratios were about 0.001297 and 0.000009102,
respectively, under the thresholds in the frozen `PROTOCOL.json`.

The 111-mode bank qualification is a value/continuation check, not a transfer
of moderate-rate raw-parameter gradient accuracy to its extreme rates.
These are finite numerical cases. Real-arithmetic equality and indexing are
proved in `DERIVATION.md`; whole-domain floating-point equality is not claimed.

Actual environment: Python 3.12.16, Torch 2.10.0+cpu, F64 CPU, one Torch thread.
The qualification interval was 2.880472 seconds and includes both methods,
autograd and finite differences. It is not an isolated inference benchmark.
There was no training, GPU task, cloud allocation or HIA execution. Existing
local Torch was used. The candidate and frozen upstream bytes remained
unchanged throughout this execution.

## Complexity and limits

For B=1, W=8 and M=111, the visible upstream `lag` and `triangular` tensors
alone and the candidate's one carried state have these calculated sizes:

| T | Upstream two T*T tensors | One streaming state | Returned full output |
| ---: | ---: | ---: | ---: |
| 32 | 16,384 B | 7,104 B | 2,048 B |
| 128 | 262,144 B | 7,104 B | 8,192 B |
| 512 | 4,194,304 B | 7,104 B | 32,768 B |
| 2,048 | 67,108,864 B | 7,104 B | 131,072 B |
| 8,192 | 1,073,741,824 B | 7,104 B | 524,288 B |

These columns do not compare measured peak RSS. Streaming arithmetic also
has temporary states and coefficient/readout workspaces. Its full output is
linear in T; autograd additionally retains intermediate state graphs, also
linear in T. The old dense work is O(T²BW), while the recurrence is O(TBWM).
Short sequences may favor the matrix implementation. No speedup percentage
or total training-memory reduction is asserted.

## Reproduce

From the repository root, with the stated Torch environment available:

```bash
python tools/hcsn/streaming_theta_20261230/qualify.py \
  --output /absolute/new/qualification-directory
```

The destination must not already exist. The runner saves its source files
before execution, retains each check including failures, and writes the
complete result. The archived first execution is `results/local_v1/RESULT.json`;
`EXECUTION.json` binds its digest, protocol, counts and actual environment.
`results/local_v1/sources/` contains the exact executed source snapshot.
`COMPLEXITY.csv` contains the calculated shape counts used above.

The next integration is an explicit model/owner adapter with the same mode
order, dtype, model/parameter identity and timing semantics. HIA coefficient
preparation, native recurrence, checkpoint persistence, adoption and cold
recovery require their own qualifications. The scalar contract is included
in `DERIVATION.md` for that work.
