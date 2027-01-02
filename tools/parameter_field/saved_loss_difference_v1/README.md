# Saved-model loss difference

This package verifies a weighted NLL change from actual saved parameter bytes with bounded rational intervals. The recorded 50,000-output continuation has a strictly positive training-loss decrease; the original global-gap and eta acceptance conditions remain separately unevaluated.

- [README_ZH.md](README_ZH.md): mathematical scope, actual results and complete cost accounting.
- [CHECKOUT_USAGE_ZH.md](CHECKOUT_USAGE_ZH.md): runnable commands from a new repository checkout.
- [DESIGN.md](DESIGN.md): directed logarithm bounds and finite-work analysis.
- [results/loss.json](results/loss.json): exact interval and per-sample details.
- [release_validation/README_ZH.md](release_validation/README_ZH.md): 28 checks executed once in an isolated checkout.
- [saved_loss_difference_v1_20270102.tar.gz](evidence/saved_loss_difference_v1_20270102.tar.gz): preserved actual payloads, inputs, frozen sources and independent reviews.

```bash
python -B -m tools.parameter_field.saved_loss_difference_v1.run_independent_checks
```

The archive and its manifest describe the frozen scientific delivery. The checkout usage and release-check adapters were added afterwards without modifying that archive.
