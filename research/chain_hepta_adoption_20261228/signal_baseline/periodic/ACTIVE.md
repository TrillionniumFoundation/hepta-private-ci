# Execute the periodic assignment before inference

This is an exploratory measurement on the existing DSADS folds. Freeze the
P213 choices first. Slot 0 of each fold goes to the spectral release, the
other three slots go to the original mean_8 masks. Only the selected windows
enter each path. The comparator sends every window to gru_initial.

Use the existing transfer and signal study layout with an absolute STUDY
directory (sports159, adjacent to signal197 and release203), the frozen
encoder directory ENCODER, and an empty writable OUTPUT containing active.py.
Run from the HAR experiment directory with the same CPU environment. For
each ID in 0 1 2 3, use a fresh interpreter and read the script on stdin.
The transfer module reads the first two arguments during import.

```sh
for id in 0 1 2 3
do
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
    python3 -B -s - "$STUDY" "$ENCODER" "$OUTPUT" "$id" < "$OUTPUT/active.py" || exit 1
done
```

The measurement used two Torch threads in network-isolated processes. It
includes representation and readout loading, selection, scoring and
intermediate accounting. Startup, prior artifact checks, raw data staging,
post-run summaries and output writes are outside the timer. The peak RSS
field covers the process. The wall times below describe this harness only.

| ID | Arm | Correct / 9,120 | Encoder calls | Encoder rows | Seconds |
|---|---|---|---|---|---|
| 0 | baseline | 6,322 | 12 | 27,360 | 11.582 |
| 1 | routed | 6,484 | 39 | 66,690 | 50.565 |
| 2 | routed | 6,484 | 39 | 66,690 | 56.145 |
| 3 | baseline | 6,322 | 12 | 27,360 | 11.392 |

Four fold digests of predictions repeat within each arm. Subject, class and
fold totals agree with the earlier position counts. Correct windows per
mean wall second are 550.34 and 121.53 respectively. This is a quality
gain with a high observed cost. There are just two repeats per arm on
previously examined inputs. No new holdout, deployment claim or evidence
of independent use follows from this measurement.
