# Independent saved-artifact verification

These scripts use Python's standard library and NumPy. They do not import
Torch, import the frozen scientific modules, replay a model, train a classifier,
or solve a new ridge fit. The result distinguishes a consistent record from a
successful scientific gate or completed training schedule. A correctly recorded
negative scientific result is retained as negative.

## Qualification: completed arithmetic review

`HAR_QUALIFICATION_RAW_REVIEW_V1.json` contains **80 passing checks** for the one
formal qualification collected under the V2 runtime wrapper. The scientific
qualification protocol remained V1. All 203 panel inputs and actual FP32-rounded
inputs match. Across the three dtype/device cases, 2436 saved values and 9744
saved Jacobian components were checked against the frozen thresholds. A separate
scalar reference independently checked the producer's analytic reference arrays.

| Saved case | Maximum value error | Maximum Jacobian error |
|---|---:|---:|
| FP64 CPU | 4.440892098500626e-16 | 1.0658141036401503e-14 |
| FP32 CPU | 6.156868401774318e-7 | 1.0193943431602293e-5 |
| FP32 CUDA | 6.156868401774318e-7 | 1.0267581345146937e-5 |

These are arithmetic recomputations from saved actual/reference arrays, not a
second Torch run. The separate scalar reference differed from the saved
reference by at most 8.881784197001252e-16 in values and
1.4210854715202004e-14 in Jacobians. Source identities, case order, support/range
decisions, finite flags and aggregate gate decisions agree.

**Classifier scope:** V1 saved eight classifier smoke-check receipts (four
architectures on CPU/CUDA), not their logits, full gradients or initial tensors.
The audit checks their shapes, static parameter counts, initialization/finite
claim types and decision logic. It does not independently recompute unsaved
classifier tensors. This limit is embedded in the machine-readable report.

```sh
python verification/verify_qualification.py \
  --protocol qualification_protocol_v1.json \
  --artifacts QUALIFICATION_RESULTS_DIRECTORY \
  --output QUALIFICATION_REVIEW.json
```

The qualification verifier and its two dependencies are pinned by their hashes
inside the completed review. They are kept unchanged after publication.

## Seed-job verification

`verify_saved.py` and the four training-specific helpers are prepared for the
saved seed outputs. They check source/protocol/qualification/software identity,
the dataset package digest, subject partitions and training-only preprocessing
statistics. They independently recompute validation F1/accuracy from every
saved confusion matrix, checkpoint selection and first-observed threshold costs,
all selected validation/test metrics from raw logits, and ridge equation
residuals from saved Gram/RHS/coefficients. Test labels, subjects and official
window indices must match the frozen data package.

The ridge check computes `(G + lambda*D) @ W - RHS`, with an unpenalized
intercept. It does **not** refit `W`. Its relative backward residual threshold
is 1e-11. Feature-standardization summaries and Gram diagonal/intercept
consistency are also checked, without claiming to regenerate the unsaved raw
encoder feature matrix.

The full neural schedule requires 1880 updates, 238480 training examples,
55600 validation examples and one 2947-example test per model. Partial records
are checked as prefixes: successful updates, completed forward/backward calls,
the current epoch's completed batches and any incomplete validation/test pass
must reconcile. Every count field must be recognized. No test metric is accepted
without a complete declared schedule and exactly one test start.

```sh
python verification/verify_saved.py \
  --protocol protocol_v1.json \
  --artifacts EXTRACTED_ARCHIVE/results \
  --dataset dataset/uci_har_official_v1.npz \
  --qualification QUALIFICATION_RESULTS_DIRECTORY/summary.json \
  --output SEED_REVIEW.json
```

For native archives, the raw preprocessing charge receipt is read from
`EXTRACTED_ARCHIVE/preparation/preparation_receipt.json`. Its hash, embedded
content and budget charge are checked. Shared preparation/setup costs remain
separate; they are not arbitrarily divided among models.

**Training scope:** nonselected validation logits are not retained, so their CE
values and the online batch training loss can only be checked as finite receipts.
Checkpoint files are hashed without deserializing their tensors. Initial encoder
hashes and CUDA timing/memory values are cross-checked as receipts rather than
independently remeasured hardware events. A selected model's saved prediction
metrics and the ridge normal equations do receive independent raw arithmetic.
