# Reproduction and archive layout

The complete raw arrays are in fit_checkpoint.tar.gz and fresh_checkpoint.tar.gz.
The first archive contains fit/, fit_process.log and fit_outer_receipt.json; the
second contains fresh/, fresh_process.log and fresh_outer_receipt.json. Archive
identities are recorded in the delivery manifest and Git tree. Extract only into
a new directory; preserve the original archives and historical JSON files.

Use the parent research folder's fetch_inputs.py, UPSTREAM_INPUTS.json and
ORIGINAL_FETCH_RECEIPT.json to restore all 120 exact inputs. The numerical script
expects UPSTREAM_INPUTS.json in the parent of the input root. The following
example assumes an empty /tmp/hepta-continuation-67ad8f workspace and that this
folder's source files and archives have been copied to its query_decoder child:

```bash
python fetch_inputs.py --destination /tmp/hepta-continuation-67ad8f/inputs
```

Run new computations under new output names, never over the archived fit/fresh:

```bash
python run_bounded.py fit --input-root /tmp/hepta-continuation-67ad8f/inputs --output ./fit_replay
python run_bounded.py evaluate --input-root /tmp/hepta-continuation-67ad8f/inputs --fit-dir ./fit_replay --output ./fresh_replay
```

The wrapper supplies the declared one-thread environment and enforces the
180-second outer deadline. The study currently requires Linux for its observed
process-thread check. Python/NumPy/SciPy versions and machine details are in the
execution receipts. This is a new run: report its own timings and source checks.

For the independent no-refit checker, preserve independent_replay.py exactly as
executed. Its ROOT and INPUT constants name the original /tmp paths above; its
output location is its own directory. Restore the archived fit/ and fresh/
there, copy the checker into a separate empty replay-output directory, and run:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 python independent_replay.py
```

That checker independently reconstructs designs, scores and selections; it does
not refit. It reproduces six generator datasets and performs small forward and
counterfactual checks. It writes new audit JSON alongside its copy, so use an
empty output directory rather than overwriting the historical audit. If a
different filesystem layout is necessary, change path constants only in a
separate copy and disclose that copy's source identity.
