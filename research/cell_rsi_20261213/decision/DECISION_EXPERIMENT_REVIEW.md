# Frozen decision experiment handoff

The diagnostic has not been executed by the implementation or review agents. Only source parsing, compilation without execution, literal-protocol inspection, and hash checks were performed. Scientific execution is delegated to the root task through HeptaRuntime/Kaggle after this freeze.

## Frozen identifiers

- `decision_experiment.py`: SHA-256 `7919948a7b8b181107b2ce694301b794c20fe745ae1c311769607db16d68bb87` (265 lines).
- Canonical protocol JSON: SHA-256 `59a36559d91b3153dd851da7f92d60bf435a8eb54c09db9f9820d80a30bf0205`.
- `decision_credit.py`: SHA-256 `ebc40b0d0ca877f0b23fb22261c84752707f153eb3fdc31c91f6d05d03eda944`.
- `test_decision_credit.py`: SHA-256 `35d885bcf3b85483b540e09a19d26dcaff90014daf8353ab8ab442aaf6d71164`.

The module and tests were restored after the executor reset, and their exact hashes match the already validated original files. `VALIDATION.json` records that original seven-test run; it does not claim that the new scientific diagnostic was run.

Source and protocol copies also exist on operator host `rog` at `/home/qian-qi/hepta-cell-rsi-0a099607-20261213/`. Transfer job `1a2724bb536-10ced-15b5a` exited 0 and printed the same three source hashes and protocol hash. Its only operations were file writes and static syntax/hash validation.

## Static review findings

The neuroscience research reviewer inspected the exact driver, module, and protocol hashes above and found no blocking issue. The review verified chosen-action-only training, exclusion of the hidden latent from the unobserved-regime features, separate evaluation/query random streams, both candidates frozen before evaluation/query creation, and 36 cases times two formal comparisons.

The 72 confidence bounds concern each trained policy versus the uniform baseline. They do not establish that IPS beats ridge. The IPS-versus-ridge query win count is descriptive only; query expected utilities do not select or fit candidates. The synthetic query report is not a real-task evaluation.

This probe jointly changes objective, optimizer, policy scale, and regularization. It cannot identify the objective alone as the cause of a performance difference. It also does not replay the repository's original 2/12-to-4/12 action regression, so no direct repair claim follows. Ordinary IPS can be sensitive to reward translation in finite samples even when its population expectation has the appropriate invariance.

Complete compute costs are outside the utility definition, and the two optimizers do not receive equal compute budgets. Timings describe in-process work only. The iid/frozen-policy confidence statement still depends on the stated data-generating and evaluation assumptions.

The script writes `decision_objective_results.json` only when invoked through its main entry point. Its only command-line override is the output path; the scientific configuration is fixed in the reviewed source. No Git operation or deployment occurs in this script.
