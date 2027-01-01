# Fixed-head native body-training pilot

The three derivative routes produced the same SGD trajectory within the frozen
numerical tolerance. They did not demonstrate improved task accuracy or an
advantage from replacing reverse differentiation. This is a completed CPU
experiment on the original fit/development split, not a training proposal.

## Design and data

The unchanged HCSNQ001 forward has eight cells, 40 active and eight refractory
bins per cell, 76 body parameters and 90 head parameters. All routes begin at
the same `trained_raw.hcsnq`. The head stays bitwise fixed. A fixed orthonormal
DCT basis restricts body updates to four coordinates. The routes compute the
same CE objective and apply the same 25 SGD updates, batch size 32 and learning
rate .01: reverse VJP projected onto the basis; four forward JVPs; or central
finite differences with step 1e-5.

The first 1,000 examples of the original 5,999-example fit split are eligible;
the fixed schedule uses 800 distinct examples. The 1,495-example development
fixture is evaluated initially and finally. It was exposed in prior research
and is not an independent test. No official-test data were opened. All details
were fixed before execution in [PROTOCOL_TRAINING.json](PROTOCOL_TRAINING.json).
[PROTOCOL_TRAINING_HISTORY.md](PROTOCOL_TRAINING_HISTORY.md) preserves the
unexecuted proposal and the data-source correction made before any outcome.

## Actual outcome

| Quantity | Reverse | Four JVPs | Central differences |
|---|---:|---:|---:|
| Initial development CE | 0.883198641832850 | same | same |
| Final development CE | 0.883036591670441 | 0.883036591670441 | 0.883036591670368 |
| Initial correct / 1,495 | 1,135 | 1,135 | 1,135 |
| Final correct / 1,495 | 1,134 | 1,134 | 1,134 |
| Training wall seconds | 1.257203984 | 2.751608548 | 5.229031688 |
| Route total wall seconds | 3.450078111 | 4.958473737 | 7.395399533 |
| Retained training forwards | 800 | 800 | 0 |
| Omitted training forwards | 0 | 0 | 7,200 |
| Derivative work | 800 VJPs | 3,200 JVPs | 6,400 perturbed forwards |
| Initial + final evaluation forwards | 2,990 | 2,990 | 2,990 |
| Changed head coordinates | 0 | 0 | 0 |

The 6,400 perturbed forwards are included in the FD route's 7,200 training
forwards; they are not an additional count. The 800 remaining forwards measure
the current sample loss. Route totals include input loading/setup, both full
development evaluations, training, final models and prediction output. The
shared preflight, compilation, transfer and orchestration are separate.

All 166 parameter CE derivatives were compared against two difference steps
at original fit example 17 before training. All 332 checks passed, with maximum
scaled error `4.311203900466541e-9`. Across 25 updates and four coordinates,
the 200 JVP/FD versus reverse comparison rows passed the same 1e-6 gate.
Maximum path gradient errors were `3.6208291486302345e-16` for JVP and
`8.103087726878013e-11` for FD. Reverse and JVP final logits are identical;
FD differs by at most `8.816281038548368e-12`, with no prediction disagreement.

`passed=true` in the result means numerical consistency. CE decreases by about
0.000162 while accuracy decreases by one example, from 75.9197% to 75.8528%.
There is no quality-success gate, time-to-quality advantage, independent-test
improvement, or foundation-model result here. This single, fixed execution
order also does not establish a distribution of timings. Forward derivatives
remain gradient training; central differences estimate gradients. Neither is
weight-space programming or gradient-free internal weight editing.

## Execution and retained evidence

The completed desktop Linux CPU job is `1a29b4a8f2d-d253-6e33`, with confirmed
terminal success and exit 0. Compilation used rustc 1.95.0 and took 3.145661474
wall / 3.975854 CPU seconds. The full pilot process took 16.353789931 wall /
16.350601 CPU seconds. The cumulative child RSS high-water mark includes the
compiler and is not an isolated training-memory measurement.

[TRAINING_RAW.zip](TRAINING_RAW.zip) retains the exact compiled sources,
original forward/fixtures, 332 preflight rows, all step/comparison/prediction
CSVs, final models, input identity manifest and original execution record.
Its SHA-256 is
`504a0d139bd93e9ec818eea8c1370e5929a50ed94d9f74d5a430c99dfdbe9ba9`.
The large fit input is restored from the pinned original archive rather than
duplicated in the result zip. [TRAINING_RESULTS.json](TRAINING_RESULTS.json)
and [TRAINING_EXECUTION.json](TRAINING_EXECUTION.json) provide summaries.

An independent saved-output audit recomputed CE/argmax from all final logits,
all 300 scalar SGD updates, final body reconstruction and frozen-head bytes.
Its 77,342 arithmetic/identity assertions passed without re-executing the model;
see [SAVED_TRAINING_AUDIT.md](SAVED_TRAINING_AUDIT.md). Initial native logits
were not retained, so that audit does not claim to independently recompute the
initial native CE. The separate earlier synthetic VJP job remains unknown.

## Reproduce

Use a new output directory, the pinned fit-input reconstruction and Rust:

```sh
python3 tools/hcsn/qvi_sensitivity_20261221/restore_training_inputs.py --output /tmp/hcsn-original-fit
rustc --edition=2024 -O tools/hcsn/qvi_sensitivity_20261221/train_compare.rs -o /tmp/hcsn-train-compare
/tmp/hcsn-train-compare codex-rs/hepta-neuron/fixtures/hcsn_qvi /tmp/hcsn-original-fit/fit_inputs.bin /tmp/hcsn-training-new tools/hcsn/qvi_sensitivity_20261221/PROTOCOL_TRAINING.json
```

The driver uses the original input schema and original forward; failed
preflight prevents training. Reproduction creates a new observation with its
own host/toolchain/timing. It does not replace the retained original result.
