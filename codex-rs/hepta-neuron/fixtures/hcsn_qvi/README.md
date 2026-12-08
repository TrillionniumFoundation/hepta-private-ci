# Frozen HCSNQ001 numerical and native integration fixtures

These fixtures are immutable regression inputs for the 166-parameter, eight-cell full-law QVI research model. They are not production admission evidence or an activated model. The pre-existing HCSNPD01 / PEN fixture family remains separate.

`MANIFEST.json` identifies the independent NumPy oracle, synthetic teacher, per-tick state fixtures, and their hashes. `TRAINED_EXPORT.json` identifies the real Colab-trained raw and anchored checkpoints, training-only development split, exact export procedure and frozen Torch FP32 predictions. These are development examples, not the official test set. The anchored head is algebraically folded; inference does not perform an additional anchor evaluation.

The reproducible exporters are `hcsn_qvi_native/build_golden.py` and `hcsn_qvi_native/export_trained.py` in the retained research report bundle. Their CLI arguments accept explicit source, result and output directories. The Rust integration tests embed bytes with `include_bytes!`; BUILD.bazel declares every embedded file, so the test does not assume a Cargo-only working directory.

`hcsn_qvi_golden.rs` checks all per-tick boundary, active-law, refractory-age, escape, observation, drive, target, velocity and readout quantities against NumPy. `hcsn_qvi_trained_predictions.rs` checks all 1,495 development predictions for each frozen model against retained Torch outputs, with explicit f32-to-f64 tolerances and zero argmax disagreements. The two trained accuracies are retained observations (1,135 / 1,495 and 1,357 / 1,495); this test does not retrain or select checkpoints.

The Agentd consumer tests reuse only the raw model and one full NumPy trace. They create temporary Memory Replay grants and test-signed owner publications, then verify cold loading, numerical prediction, source revocation, dataset withdrawal and rejection of malformed signed candidates. Their outputs retain DENY_ALL authority and never activate an external worker.
