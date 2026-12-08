# Sealed variable-projection inference package

This directory contains the exact nine selected model files from the completed
three-seed variable-projection study. It performs inference only. It has not
downloaded, opened or evaluated the official Pendigits test set.

The families are explicitly separated:

| Prefix | Hidden-layer training |
|---|---|
| `qvi_ridge_frozen_` | No hidden update; conditioned ridge head only |
| `qvi_direct_vp_` | Forward-only direct search on all 76 hidden parameters |
| `qvi_bp_vp_adam_` | **BP comparator**, exact autodiff variable-projection Adam |

Each prefix has seeds `271`, `577`, `911`. All nine use the identical 166-parameter
QVI recurrence, with a complete 40-cell active law, 8-cell refractory queue and
escape ledger per neuron. The third family is not called no-BP merely because
its output head was solved analytically.

## Inference API

With this directory on the Python import path:

```python
import loader

# coordinates has exactly 16 original numeric coordinate columns, no labels.
# No train/test file discovery or data loading is performed by this function.
scores = loader.predict("qvi_direct_vp_271", coordinates, batch_size=256)
predicted_class = scores.argmax(axis=1)
```

`loader.manifest()` lists the model IDs, exact NPZ SHA256 values and conventions.
`loader.load_model(model_id)` checks the selected file's digest and seven finite
parameter-array shapes. An alternate package directory can be supplied through
`root=...` to these APIs. Only NumPy and the Python standard library are needed.

Inputs must be original `N x 16` coordinates in `[0,100]`. The fixed encoder
converts eight positions into xy, successive difference and a fixed positional
coordinate, then repeats each position ten times. Computation uses float64.
No input mean or variance is fitted to evaluation rows. The model's final
readout is already compiled into raw feature coordinates:

    scores = features @ readout + offset

Do not re-estimate feature centering/scaling or fit the output head again.

## Qualification already performed

`DEV_INFERENCE_QUALIFICATION.json` verifies all nine models against all 1495
already-retained development logits. The maximum absolute score difference
between the portable NumPy recurrence and original Torch results is
**1.5543122344752192e-13**, and every predicted class agrees. Independent dense-law
checks cover complete active/age/escape state, features, boundaries and events.
The qualification took 6.8164 seconds and used only the original training-file
bytes with their pinned SHA. It made no model change or new selection.

The original seed 271 archive itself was unavailable. Its three model files were
later reconstructed at the exact previously recorded iteration counts, and all
three complete NPZ byte hashes match the independently retained original stdout.
The manifest records this provenance; recovery time remains separate from
original training cost. Seeds 577 and 911 are directly collected original files.

## One-time future test boundary

This package does not choose which families enter a future test, select seeds or
define test reporting. The parent campaign must seal that protocol and its model
list before obtaining the official writer-independent split. Exploratory forward
projection, path correction and causal projection pilots are intentionally not
included. Their observed development results do not change these nine selected
files or their frozen training protocol.
