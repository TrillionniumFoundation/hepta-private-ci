# Paired cost of within-fold reuse

[已验证] The timing script is for the two fixed local catalogs. The CPU receiver is from commit ff39690aebdfd651aa86e2812a10aac6776751b6, with the plan and receiver checked by digest. Each A runs without sharing and each B enables the equality search. Each letter includes the initial version followed by the selected one. CPU trial order was AB, BA, AB, BA in the same interpreter with two intra-op threads. All sixteen score records, after removing added work counters, equaled the two original native reference records from 6c2f6974a6e9355dda06fb041aef3ad337627566. Only the measurement process was sampled for peak RSS (501,348 KiB). It cannot be divided among treatments.

| B / A median of paired ratios | Initial | Selected | Both versions |
|---|---:|---:|---:|
| Wall | 0.3407 | 1.0669 | 0.7177 |
| CPU | 0.3328 | 1.0895 | 0.7103 |
| Wall without first pair | 0.3604 | 1.1174 | 0.7370 |
| CPU without first pair | 0.3443 | 1.1444 | 0.7137 |

The four combined wall ratios were 0.47809, 0.76568, 0.73703 and 0.69827. Each ratio divides the sum of two sharing times in one pair by that pair's unshared sum. Median absolute savings were 56.114 wall seconds and 108.159 process CPU seconds. A separate native run overlapped the first pair. Later runs also shared host resources. This is a descriptive sensitivity calculation, not a confidence bound. All three later selected-only pairs took longer in B even though all 27 forwards still ran. The whole-run observation alone does not establish the cause.

[已实现] Capture a fresh original native reference with the original **consumer**, keeping the identical fixed head and seed payloads. Use the corrected read-only staged input bind when running from tmpfs. Preserve reference files separately from any measurement output. Pass paths to the two frozen study directories, and run in the matching Hepta working directory so its tools package resolves. These commands use the local script's standard input for the timed runner. Do not use a new candidate source to compare old timing artifacts.

```sh
set -eu
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
cd "$HEPTA"
"$PYTHON" -B -s - "$MEASURE_SRC" "$PAYLOAD" "$REFERENCE" "$EMPTY_TIMING" "$DSADS" "$MHEALTH" < "$MEASURE_SRC/measure.py" > "$TIMING_LOG"
cp "$TIMING_LOG" "$EMPTY_TIMING/timing.log"
cd "$MEASURE_SRC"
"$PYTHON" -ISB -c 'import hashlib,json,pathlib; print(json.dumps({p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()for p in ("consumer.py","PLAN_ZH.md")}))' > "$SOURCE_PINS"
"$PYTHON" -ISBO pairs.py "$EMPTY_TIMING" "$REFERENCE" "$SOURCE_PINS"
```

PAYLOAD points to the stage output containing catalog.json, initial and selected. REFERENCE contains trial0.json, trial1.json and pins.json. EMPTY_TIMING must not yet exist. All file and directory variables are absolute. The plan, receiver and measurement program are hashed before the timed sequence. The counter check uses per-fold state and compares the result digest outside the timer. Raw task files needed during analysis, model loading, feature and readout computation and numerical checks are in scope. Imports, first packet transfer, catalog read, reference comparisons, warm restart and receipt verification outside analyze() are excluded. The experiment does not predict delivered jobs per second.

[未解决 / 纯概念] A separate routing decision may bypass search when catalog members are all different. Its effects need a measured comparison. The selected-only slowdown in this run should not be extrapolated to all unequal models.
