# Conditioning on the stimulus within each 200 ms window

This secondary analysis was specified after observing the 200 ms interval-jitter result. It additionally conditions on the recorded current. Within each trial and each interval from 50 ms onward, a 5 ms input bin is classified as above the median current or at/below that median for the same interval. The observed spike count in each current class is held fixed. A constant input produces one class. We retain the original acquisition grid and 2 ms minimum ISI both within and across windows. Among 782 intervals containing spikes, 551 had both current levels. They contained 1,213 of the 2,059 events.

| Match tolerance | Actual | Uniform time given clock and current class, mean | Gain in donor-average F1 | One-sided donor p | Adjusted for five tolerances |
| ---: | ---: | ---: | ---: | ---: | ---: |
| ±2 ms | 35 | 35.34 | −0.00627 | 0.91270 | 0.99835 |
| ±5 ms | 89 | 85.00 | −0.00515 | 0.76870 | 0.98740 |
| ±10 ms | 170 | 153.84 | 0.00549 | 0.24635 | 0.61590 |
| ±20 ms | 294 | 257.88 | 0.02514 | 0.00095 | 0.00890 |
| ±50 ms | 493 | 445.63 | 0.01644 | 0.00255 | 0.02230 |

The expected ±10 ms count increased from 138.89 for the 200 ms clock alone to 153.84 with its binary current stratum. The unchanged observed count is 170. The donor-bootstrap 95% interval for the additional mean F1 over this null is [−0.01656, 0.02627]. The corresponding intervals include zero at ±20 and ±50 ms even though the fixed-panel conditional tests reject. Coarse temporal structure is shared with input-current changes. Future confirmation would also need new donors, richer drive/history conditioning and repeated presentations. The binary rank tag is a low-dimensional control for the supplied 5 ms current, leaving finer amplitude, local variation and stimulus-response latency available to produce residual associations.

The implementation samples times within each trial/window/current-class independently and uniformly, rejecting the whole within-window configuration on any minimum-spacing violation. It then rejects the entire trial on a cross-window violation. Every admissible sorted configuration with the same counts has the same number of labeled permutations. Therefore both conditioning steps preserve the desired uniform null. Evaluation uses the same 19,999-surrogate donor statistic and multiple-tolerance adjustment as the parent report.

The current tags come from the same bound Allen Cell Types Database records as the observed spike times. The compressed 1.6 kB file is sufficient for offline replay with the supplied parent event panel. [Original specific sources and terms](../SOURCES.md)

```sh
OPENBLAS_NUM_THREADS=1 python current_condition/test_current.py --output replay_current.json
```
