# DSADS process pairs with portable members

The study uses the previous sports159 transfer directory, the matching frozen
encoder material, the HAR working directory, and the original NumPy test
folds. Put the sibling periodic/active.py, this directory's compact.py,
members.py, pair.py and the sports/ export in one private working directory
PACK. Use a new OUTPUT. Do not stage weights in the repository. The
experiment checks the original manifest digest. A rebuild in a different
numerical environment might have different bytes. The reference CPU
processes used two Torch threads and one OpenBLAS thread.

```sh
for n in 0 1 2 3 4 5 6 7
do
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
    python3 -B -s - "$STUDY" "$ENCODER" "$PACK" "$OUTPUT" "$n" < "$PACK/pair.py" || exit 1
done
```

Each process ran with its own isolated network namespace. Baseline B
indices were 0, 3, 5 and 6. The other four were signal S. Pair successive
processes in the order BS, SB, SB, BS. Time covers application-side
model loading, classifier bookkeeping, feature computation and scoring.
Startup, imports, raw data collection, input normalization and result
export are outside the timer. Both arms received identical test folds.
The package includes normalization parameters, which are not needed a
second time after preparing those inputs.

| Path | Correct | Mean wall s | Mean user + sys s | Correct per wall second |
|---|---|---|---|---|
| B | 6322 | 11.952 | 20.808 | 528.94 |
| S | 6690 | 2.303 | 2.163 | 2905.01 |

All four signal runs were faster, with paired B/S time ratios 5.268, 5.256,
5.723 and 4.644. Total correct over total wall time gives a rate ratio
of 5.492. The baseline fold outputs match both previous baseline runs
checked earlier. Signal predictions match the nine-fold study on all four
DSADS folds. Input digests and prediction digests were checked separately.

The programs implement different decision functions. The timing includes
each program's own validation and accounting. This comparison cannot
isolate neural computation, establish a population-level speed claim,
or measure service throughput. The host was shared. Data transfer,
independent evaluation, consensus, and settlement are outside the timer.
