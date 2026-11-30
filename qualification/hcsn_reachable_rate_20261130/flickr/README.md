# Run the new three-seed qualification

The sealed input is a regular file already on the ROG node, owned by the earlier authorized request `hcsn-approved-nonlexical-million-flickr-20261129`. The read-only source path is the default in `panel.py`; the programs never launch the previous job. All seven files in this directory (including this guide) contain only code, protocol and public-sized scalar bank parameters. Keep feature arrays, model checkpoints and held rows inside the authorized research environment.

Use an idle ROG AMD Radeon 8060S with its installed PyTorch/ROCm environment, NumPy and SciPy. Set `WORK` to the directory containing these files and `OUT` to a fresh research output directory. Set `PY` to the existing environment's Python executable. A process-wide CPU BLAS thread limit applies to both solvers.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
/usr/bin/time -p -o "$OUT-fit-process.time" "$PY" "$WORK/run.py" fit --out "$OUT"
/usr/bin/time -p -o "$OUT-score-process.time" "$PY" "$WORK/run.py" score --out "$OUT"
"$PY" "$WORK/analyze.py" "$OUT"
```

Fit seals the weights, per-arm fingerprints and individual timing components. Score enforces those seals, recomputes the train-only normalization hash, then scores every fixed candidate. Reusing the same output directory resumes after any already-completed arm. The verifier reconstructs six directions and aggregate means from the per-photo arrays and the timing totals from the component clocks. The full process times also include imports, diagnostics, duplicated numerical timing checks, persistence and other work deliberately excluded from the marginal method times. Running one experiment measurement requires roughly 9 GPU minutes for the preregistered optimizer budgets plus finite-volume forward passes, exact rankings, setup and three 16-update checkpoints. The artifact sizes and run times are measured by the actual job.

The synthetic CPU readout check uses the same production readout module; it exercises the joint spectral objective independently of ROG. The full multimodal result requires real held scores.
