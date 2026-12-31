# Fixed-feature speech training comparison

This runner implements the predeclared v1 protocol in
`research/hcsn_free_boundary_flow_20261230/WSP_SPEECH_EDIT_PROTOCOL.zh.md`
(SHA-256 `45d680fb649544ca866d704440e2ad99f19f3a292394f7a11a90348e4aef9aa7`).
Preparing this source does not execute fitting. The operator supplies the exact
private cache and source directory only after approving execution.

## Execution interface

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 -m tools.hcsn.wsp_speech_line_20261230.runner \
  --cache /operator-supplied/NDU_SPEECH_CACHE_V1/cache.npz \
  --manifest /operator-supplied/NDU_SPEECH_CACHE_V1/manifest.json \
  --ndu-source-dir /operator-supplied/frozen-original-ndu-source \
  --private-output-dir /operator-supplied/new-private-output-directory \
  --output research/hcsn_free_boundary_flow_20261230/WSP_SPEECH_RESULTS.new.json
```

`--theory-protocol` optionally supplies the same pinned Markdown protocol from a
different location. All actual input files are supplied by the operator; this
runner does not discover checkpoints, download data, or overwrite an output.
The private directory must be new. NumPy and PyTorch are the only nonstandard
runtime dependencies. CPU FP64 and the original 8-by-8 head layout are fixed.
The three original objective files are loaded from the supplied directory and
must match their frozen hashes: `training_implicit_ndu.py`,
`training_cotangents.py`, and `training_law.py`. They are not vendored here.

The local source package is `runner.py` plus `PROTOCOL.json`. The frozen theory
Markdown is also required at execution. No earlier HCSN research module is a
runtime dependency. The only optimized parameters are the speech last linear
weight and bias. No production checkpoint is read or written by this runner.

## Public evidence

The main JSON records original masked MSE (all 64 values plus quantiles), the
original joint 128-atom NDU, every trial and its outcome, every gradient/SVD and
evaluation count, parameter changes, all split domain coverage, source/input
identities, and nested wall/CPU timings. Trial NDU scoring uses the original
`moments(...)["rhs"]`; roots are reserved for the parent, final heads, and simple
baselines as prescribed. A zero step does not erase fitting cost. A failed
recheck retains the parent and records the rejected candidate identity.

`original_F_calls` counts explicit calls to `training_law.moments`, including
the call made by its `summary` function. The implicit root solver separately
computes its own rhs internally; that work is included in `implicit_root_calls`
and its measured time, not in `original_F_calls`. The latter is therefore not a
count of every algebraic rhs evaluation in the entire process. Batch counters
distinguish attempted and completed cached-head linear calls, including the
linear applications used to normalize directions; none is a full-model call.

An adjacent `<output>.write.json` records the aggregate JSON hash, byte size,
write time and exit code. No result is a floating-point outward error bound.
Exit 0 means the prescribed comparison completed, including possible lack of
improvement; exit 2 means a method failed or the parent violated its train slab;
exit 1 means the comparison could not complete. Failures are saved without
changing the protocol. Public output has no raw targets, H, predictions or
weights. Per-example MSE is included without sample identifiers as required.

## Private replay interface

Each arm writes `<arm>.candidate.npz` and `<arm>.candidate.json`, where arm is
`ridge` or `gd`. NPZ uses `allow_pickle=False` and contains exactly eight FP64
arrays: `W` (4096 by 64), `b` (4096), and each of
`{train,val,test}_prediction` (64 by 4096) and `{train,val,test}_mse` (64).
Predictions include padding; MSE uses the original valid lengths. All rows keep
their original cache order. Each raw array, the NPZ, and the parent identities
are bound in the sidecar. The two mutable checkpoint keys are recorded there.
The private directory uses mode 0700 and files use 0600.

`training_selection.status` and `retained_nonzero_edit` distinguish a selected
edit from a zero step or failure that preserved the parent. These files are
research head bundles, not deployment checkpoints. The strong zero and train
coordinate-mean baselines are external predictors and never become candidate
checkpoints. Their reported logits are effective `atanh(prediction)` values;
their parameter-change metric is intentionally null.

## Cost and scope

Phase timers are nested and must not be summed blindly. The overall runner
time includes dependency import, all fits/searches, checks, development, and
private serialization. Previously measured cache extraction and NPZ conversion
costs are separately included in the total with preparation. Prior transfer
time was not available; this runner performs no network transfer. Process peak
RSS is reported; separate CPU kernel time is unavailable. Public JSON writing
is measured in the adjacent receipt to avoid a self-referential timer.

The ridge arm is supervised training without backward/GD. It solves a fixed
atanh proxy, then scores the original objective. Both arms use the same 25-point
line grid, but eight GD steps and one ridge fit are not equal compute budgets.
The results can establish only this fixed-feature comparison. Existing
validation/test data are development evidence and do not establish fresh
generalization, full-model training advantage, or superiority over SNNs or
Transformers.
