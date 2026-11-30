# Exploratory half-window readouts

The revised model reads the physical cell at the complete recording and after independent resets on each half, bounds the calibrated features and increases readout regularization. All three seeds retained the same 80 updates and the same development threshold. Both backends again missed that threshold in every seed. All revised held test accuracies were 60%, with test NLL 1.0061–1.0079. Full-budget times favored the shared-power backend by 1.46×, 1.29× and 1.52×, with maximum held-logit discrepancy 5.47e−13. Richer temporal summaries and bounded activations did not close this feature gap. The 72.5% same-symbol frequency control remains the higher-accuracy model on these recordings.

Run `OPENBLAS_NUM_THREADS=1 python recheck.py` with the project sources available. All six model states and training histories are stored in results.json.
