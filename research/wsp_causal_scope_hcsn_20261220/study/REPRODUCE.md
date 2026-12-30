# HCSN fixed-body experiment: clean reproduction

## Status and scope

The recorded primary experiment is complete. It evaluated the original seven arms on each of two real checkpoints, after all 14 candidate parameter files and their hashes were frozen. The official test was evaluated once in this campaign. Its prior historical exposure remains **UNKNOWN**; these scores are not a newly established blind-test claim. The current completed directory must not be reused for another evaluation.

All 12 nonzero primary candidates lost test classification accuracy relative to their own original checkpoint. The decision receipt retains both originals and rejects every nonzero primary candidate. No live trader or production model was changed. Lower logit mean squared error did not constitute improved model capability.

The later L-BFGS-B and conjugate-gradient controls used only fit/development data and the already selected regularization. They establish convergence to the same quadratic optimum; they do not have new official-test scores. This is a label-fitted analytic-versus-gradient comparison, not a claim of completely training-free Weight-Space Programming or GPT circuit understanding.

## Public input provenance

Repository: https://github.com/TrillionniumFoundation/hepta-private-ci

Fixed source commit: `c3a090dc05ece8a6c821cd9fc39fd489ec33d38b`.

Despite its name, this repository was publicly readable when the inputs were restored. Public source location and hashes are pinned explicitly in `restore_inputs.py` and `SOURCE_AND_PROTOCOL.md`; a branch name is not a privacy boundary.

The restore helper downloads six individual files and two small archives from fixed public HTTPS URLs. It verifies both archive SHA256 values before reading exactly four whitelisted regular-file members in memory. It does not extract archive paths, persist the archives, use credentials, fetch the official test, run the model, or train anything. Its ten output inputs total 258133 bytes:

- The original NumPy oracle and model format implementation.
- The raw and anchored-folded HCSNQ001 checkpoints.
- The two retained historical Torch logit fixtures.
- The original training-only rows and original fit/development index split.
- The two originally selected parameter snapshots. The anchored snapshot comes from the anchor-resume archive, not the earlier initial archive.

UCI attribution: E. Alpaydin and F. Alimoglu, *Pen-Based Recognition of Handwritten Digits*, UCI Machine Learning Repository, DOI [10.24432/C5MG6K](https://doi.org/10.24432/C5MG6K), CC BY 4.0. The public repository remains the source of the precise processed training bytes used by this experiment. The original training split has 7494 rows: 5999 fit rows and 1495 development rows. Development was already used for checkpoint selection and historical diagnostics; it is not independent held-out validation.

## Restore-only verification

The restore helper uses only the Python standard library. In a new directory:

```bash
mkdir hcsn_reproduction
cp restore_inputs.py study.py posttest_convergence.py hcsn_reproduction/
python3 hcsn_reproduction/restore_inputs.py --destination hcsn_reproduction
```

These are instructions for a new reproduction, not commands that were rerun after publication. The helper refuses to overwrite differing existing files and accepts existing byte-identical inputs.

The actual restore-only validation in this campaign ran in `/tmp/hepta-wsp-ef9a-hcsn/fresh_restore`. All ten restored files were then compared byte for byte with the inputs used by the completed experiment. The check passed. Evidence:

- `RESTORE_VALIDATION.json`: SHA256 `a128827495a81157a2dba91bb4f2785e99d413da5e13e6bd681ba90b3e0551fa`.
- `fresh_restore/RESTORE_INPUTS.json`: SHA256 `5f6b087d16c62a8297f2097216990d1216f23de41e6e29806f66e45a5534ae0e`.
- Restore job: `1a2964b634c-d253-1973`, succeeded with exit code 0.
- Restore script SHA256: `22e01bac4eacf86c96bb327246775336a81239d885fa9baf7959553c8fee56f2`.

No model inference, fit, or official-test access was performed for this restoration check.

## Reproduce the fixed protocol in a new directory

The observed library versions were NumPy 2.3.5 and SciPy 1.16.3. Use a compatible Python environment with those versions if numerical comparisons to these receipts are needed. The primary runner uses NumPy; the convergence control additionally uses SciPy. Feature extraction is CPU work; the solved heads have at most 90 writable parameters.

```bash
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1

python3 hcsn_reproduction/study.py prepare
python3 hcsn_reproduction/study.py qualify
python3 hcsn_reproduction/study.py fit-dev
```

Run these stages in order and stop if any assertion fails. Preparation checks the original training split, normalization, reconstruction of the development fixture, and fixed input identities. Qualification compares NumPy outputs against the retained Torch outputs on all 1495 development inputs before fitting. Fitting uses only the 5999 fit rows, selects the ridge regularization from development logit MSE, gives the same regularization to the matched 512-step Adam arm, and writes the immutable `FREEZE.json` plus all 14 candidates.

The original protocol chose regularization from the ridge arm for each checkpoint and coordinate mask. It did not independently tune Adam. Adam has a fixed step budget and is not a wall-time-matched or converged baseline. Those limitations must stay attached to any reproduced results.

Only after that freeze, the historical evaluation command is:

```bash
python3 hcsn_reproduction/study.py evaluate
```

This downloads the original public UCI zip, verifies the zip and test-member hashes, and scores exactly the frozen 14 candidates. It creates an immutable attempt marker before accessing test bytes. Do not use this command in the completed campaign directory, select candidates after reading scores, or describe a later reproduction as new independent evidence. The original aggregate result is `TEST_RESULT.json`, not `RESULT.json`.

The corresponding post-test fit/development convergence control can then be reproduced with:

```bash
python3 hcsn_reproduction/posttest_convergence.py prepare
python3 hcsn_reproduction/posttest_convergence.py run
```

That script rejects opening the local official-test file or `TEST_*` artifacts. It does not reselect regularization, amend the original 14 candidates, or compute additional test scores. Its original-coordinate gradient residual and stable quadratic-gap criteria are recorded in `POSTTEST_CONVERGENCE_PROTOCOL.json`.

## What the numerical comparison proves

For a fixed body and a fixed writable coordinate mask, the fit-only quadratic is

\[
J(D)=\frac{1}{2n}\lVert X(\theta_0+D)-Y\rVert_F^2
      +\frac{\lambda}{2}\lVert D\rVert_F^2.
\]

The ridge penalty is on the parameter change and includes bias where bias is writable. It uses the same target, coordinates, and regularization as the matched gradient arms. With positive regularization, `H = X.T @ X / n + lambda * I` is positive definite, and the closed-form solution is the unique optimum within that head:

\[
J(D)-J(D^*)=\tfrac12
\operatorname{tr}((D-D^*)^T H(D-D^*))\geq0.
\]

Both post-test gradient controls met the recorded convergence criteria and agreed with the ridge solution on development predictions. This closes the optimizer-convergence question for this quadratic. It does not validate the surrogate for classification, repair the frozen representation, or establish optimality for Hepta Neuron/NDU end-to-end objectives.

## Exact primary outputs and limitations

- `PROTOCOL.json`, `PREPARATION.json`, and `PARITY.json`: frozen setup and original-Torch parity.
- `FIT_DEV.json`: original fit/development record, 66461 bytes. Its SHA256 is `827b5ad500e4f7767f218cbf197499a5b7c806b0b740bdf6a226053dab97964a`.
- `FIT_DEV.compact.json`: complete JSON-equivalent 43376-byte publication mirror, SHA256 `29ae6903b3b52dafd80637112725855a19be0f1ebefaa18cc6a3c056846c3c8b`. `FIT_DEV_COMPACT_RECEIPT.json` records the exact equivalence check. It is not the byte-identical file pinned by the original freeze.
- `FREEZE.json`: the 14 original candidate filenames, SHA256 identities, and protocol/report bindings.
- `TEST_ATTEMPT.json` and `TEST_RESULT.json`: the single test attempt and its aggregate result.
- `POSTTEST_CONVERGENCE_PROTOCOL.json` and `POSTTEST_CONVERGENCE_RESULT.json`: fit/development-only convergence controls.
- `DECISION_RECEIPT.json`: keep both original checkpoints, reject all 12 nonzero primary candidates.
- `PREDICTION_PERSISTENCE_LIMITATION.json`: per-row test predictions were not saved. Only aggregate metrics and paired correct/incorrect counts persist. Test was not rerun to fill this omission.
- `PUBLICATION_MANIFEST.json`: exact publishable text/script filenames, sizes, and SHA256 values.

The original 14 primary binary candidate files remain in the completed remote work directory and can be regenerated by the runner. The two original checkpoints and 12 later convergence-control candidates also remain there. They are omitted from the publication bundle. Neither original data archives nor private trading data, Laya model weights, credentials, or orders are included.

The independently written review is maintained separately at `/tmp/hepta-wsp-ef9a-runtime-context/INDEPENDENT_EXPERIMENT_REVIEW.md`. Its recorded SHA256 is `7449d9c4dd41c480a56d8c0e651ed9232d62e0580ef35743b567b26b01bcc716`. It statically verifies saved hashes/body/coordinate invariants and the result receipts; it did not rerun model inference or optimization.
