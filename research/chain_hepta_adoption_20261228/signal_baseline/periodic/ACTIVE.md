# Execute the alternating assignment before inference

This is an exploratory measurement on the existing DSADS folds. Use the
frozen P213 choices. Even positions of each fold go to the spectral
release. Odd positions go to the original mean_8 masks. Only the selected windows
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
| 0 | baseline | 6,322 | 12 | 27,360 | 17.886 |
| 1 | routed | 6,368 | 39 | 44,460 | 34.555 |
| 2 | routed | 6,368 | 39 | 44,460 | 29.163 |
| 3 | baseline | 6,322 | 12 | 27,360 | 9.948 |

Four fold digests of predictions repeat within each arm. Subject, class and
fold totals agree with the earlier position counts. Correct windows per
mean wall second are 454.27 and 199.88 respectively. This is a quality
gain with a high observed cost. There are just two repeats per arm on
previously examined inputs. No new holdout, deployment claim or evidence
of independent use follows from this measurement.

The parent commit measures SMMM and this revision measures SMSM. Both
use the original fold order. The choice of SMSM follows exploration of
the same data. Of 81 ordered four-slot words drawn from B (baseline),
M (mixture) and S (spectral), 18 satisfied all three original criteria
on both tasks for every independent per-person rotation. At least two
M positions were required. SMSM and MSMS used the fewest baseline
positions among those using two M positions. SMSM was chosen to start
with S like the previous experiment. Only DSADS was timed here.

The baseline prediction digests match both earlier runs. Baseline wall
time varied substantially across the two runs. A separate file listing
on this host overlapped the early part of this experiment. The ratio
of alternating to baseline wall times was 1.932 in the first pairing
and 2.932 in the second. Both routed runs were slower than either
baseline. Reducing encoder rows by one third relative to SMMM also
reduced correct predictions by 116. This does not justify adopting the
new setting as a speed improvement over the baseline.
