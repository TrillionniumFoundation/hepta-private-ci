# End-to-end small classifier training

Both backends trained the same one-axis HCSN on four activity labels, including the transport drift offset, input gain, reset location, 16-feature softmax readout and bias. They saw the same 32 training examples, eight development recordings, and 40 official test recordings. The threshold converting acceleration increments to three symbols and the feature normalization used only the training subset. Feature normalization was frozen at initialization. The cumulative readouts and terminal state were propagated through an actual physical-parameter VJP during all 80 full-batch Adam updates. The training clock includes calibration, forward evaluations, parameter-specific transition and Fréchet reconstruction, loss, reverse computations, Adam and the scheduled development passes. Raw-signal encoding, the one-time shared compiler invocation, initial geometry creation and final test scoring are outside that clock.

| Seed | 80 updates, dense / jump seconds | Ratio | Test accuracy (both) | Test NLL (both) |
|---:|---:|---:|---:|---:|
| 913 | .195 / .160 | 1.21× | .600 | .9713 |
| 1709 | .231 / .175 | 1.32× | .600 | .9689 |
| 2701 | .206 / .168 | 1.23× | .625 | .9621 |

For the same fixed training budget, the largest absolute difference in final test logits was 1.78e−10. Final parameter differences were at most 2.02e−12. These are three paired, sub-second timings on one CPU. Neither backend reached the prospectively specified development accuracy ≥.625 and NLL ≤1.10 together at a scheduled evaluation. Therefore time-to-that-quality is unavailable; no slower arm was assigned an artificial terminal time. The conventional linear softmax control on the same signed symbols' overall and per-half counts reached 75% development accuracy and 72.5% official test accuracy (test NLL .4723), exceeding this single HCSN readout in all three seeds. This experiment supports faster fixed-budget evaluation and BP on the represented layer. It leaves a useful-feature quality gap even on this small input encoding.

All weights, learned physical parameters, logits, feature calibration values, development histories and raw times are in results.json. Run `OPENBLAS_NUM_THREADS=1 python train.py` with the project sources in their normal locations. An optional `--repo /absolute/path/to/checkout` selects the original Hepta pricing/transport implementation.
