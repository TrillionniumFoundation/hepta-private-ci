# Reporting-only corrected producer

`compress.py` differs from the sealed original in exactly one expression: it
converts the list of null-direction residuals into a NumPy array before taking
absolute values. The optimizer, selected subsets, SVD driver, positivity step,
candidate table, numerical checks, timing procedure and protocol are unchanged.
`SOURCE_SEAL.json` gives this repaired source its own identity. The original
producer, source seal, exception, saved candidate and all scientific evidence
remain untouched in the neighboring `producer` directory.

This corrected source has only been parsed and loaded as a Python module. No
second candidate or second timing sample was produced. The passing independent
interval result belongs to the sole original saved candidate, not to an
unperformed corrected run. Future runs must be labeled as new reproductions.

## Exact input and source dependencies

The producer writes beside its own source and resolves two existing files from
the sibling `normalized_flux` directory: the pinned `arrays.npz` and the exact
`flux_operator.py`. Both are present in this package. It imports the latter for
`numpy_forward`; it does not invoke `build_kernel`, so the old price-builder
directory is not an execution dependency of this compression run.

`stage_replay.py --output` creates a new, exclusive replay root, copies all four
producer source/seal files and both flux dependencies, verifies their hashes,
and prints the paths. It never executes compression. It refuses an existing
output root, avoiding accidental replacement of scientific evidence.

From the repository root, a future reproduction can be staged and then
separately executed with these commands. Choose a fresh absolute path:

```bash
python -B qualification/hcsn_continuation_20261205/compression_v2_run/producer_reporting_fixed/stage_replay.py \
  --output /tmp/hepta-compression-v2-new-reproduction
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
  timeout 180s python -B /tmp/hepta-compression-v2-new-reproduction/producer/compress.py
```

The original candidate is recovered with the parent directory's
`restore_artifacts.py`, rather than this reproduction command. Reproducing a
new candidate does not automatically reuse the original input binding for the
independent verifier: a fresh verifier directory and the new candidate hash
must be recorded before its single verification run.
