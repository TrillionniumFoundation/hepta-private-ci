# Post-fit audit of class-dependent HX observations

This review follows the initial release of the saved scores. It replays fixed parameters and does not re-fit a model. All historical public scores remain regression diagnostics. From the source root run

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B geometry_review/audit.py DATA_DIR

The default writes JSON to stdout. The option \(\texttt{--out RESULT.json}\) writes to an unused filename inside this folder. DATA_DIR contains the original training and public_test folders identified in the pinned label protocol. The script verifies the geometry result, source manifest, weights, prior references and four data files before evaluating the heads. It imports the scalar financial reference but no fitting loop.

* Recreate all 192 fit centers and ten class prototypes. Use integer differences for radial distances and explicitly subtract a fit observation from its own class sum. Reconstruct every code, four standardized designs, all 16 score arrays and eight physical threshold arrays. Also check the prior frozen BCE and RIDGE scores used for comparisons.
* Use the full exponents of the negative branch and vectorized bisection independent of the fitting implementation. Require absolute score and threshold discrepancies below 1e-8 and exact agreement of top-1 choices. Recount all recorded comparisons and correct totals on the three splits, with macro F1 and raw one-vs-rest Brier within 1e-8. Test first-order conditions on the original features, using numerical quadrature for the true-field FY gain derivative. This audit uses a 1e-5 diagnostic tolerance and does not claim a certified objective gap.
* Apply the shared-gain formula only after verifying exact equality of gains across classes. For every DYNAMIC row compare an independent top-1 tournament with the replayed physical root and saved winner. Check all 45 unordered pairs for each row too. Use a 4096-interval table and record the smallest absolute decision margin, crossovers requiring an interior lookup and potential ties. Report any observed midpoint disagreement with row, classes and scores.
* Check constructed common-shift reversals and a calibrated multiclass case separately. Counts for the synthetic examples are disjoint from the PenDigits audit.

The thresholds above are numerical review criteria. The analytical claims and limits are in THEORY.md. Neither the audit nor the derivation compares measured wall times.
