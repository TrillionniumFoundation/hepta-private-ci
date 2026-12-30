# Frozen Fashion-MNIST retention repair

This experiment studies regularization and update budgets after a **prescribed HCSN body change**. The changed body stays fixed while its untied readout is repaired. It does not train the body, install a new capability, or establish endpoint-to-weight recovery. The three randomly initialized stems with supervised fitted heads are small research classifiers, not foundation models.

The prior digits experiment's 397 evaluation rows have already been inspected. They are not reused or described as a fresh holdout. Fashion-MNIST was chosen before reading its image or label bytes in this workflow. It is a public benchmark; its test set is not globally unknown.

## Frozen data and information

`PROTOCOL.json` fixes the numerical design. `INPUT_MANIFEST.json` fixes the official repository commit, four original gzip files, byte lengths, official MD5 values, and SHA256 values from TensorFlow Datasets metadata. The metadata and original dataset license are preserved. Obtaining those hashes did not require reading dataset images or labels.

The fixed transform pads each 28-by-28 uint8 image with two zero pixels per edge, averages nonoverlapping 4-by-4 blocks to 8-by-8, and divides by 255. No fitted statistics, augmentation, or data-dependent preprocessing is used.

| Partition | Source rows | True-label use | Purpose |
|---|---|---|---|
| Fit | First 2,000 indices of PCG64(20261230) permutation of official 60,000 training rows | Original head fit; supervised comparator reuses the same labels | Common trained-head starting point |
| Protect | Next 400 training indices | None for fitting or selection | Fixed first-32 and all-400 paired-feature solvers |
| Calibration | Next 1,000 training indices | None for fitting or selection | Select changed-body candidates using forward KL |
| Test | All 10,000 original official test rows in source order | Final scoring only | Evaluate sealed candidates and selections |

The original training label file is decoded, but only the selected 2,000 labels are passed to fitting. Protection and calibration labels are never supplied to fitting or selection. Both old and changed features for all 3,400 selected training-source rows are computed and shared. A 32-anchor solver therefore does not mean that this entire comparative study accesses only 32 examples.

Labels, teacher probability vectors, paired forward evaluations, calibration observations, and computation are different resources. The supervised refit makes an additional supervised use of the same 2,000 labels on changed features. Repair consumes paired observations and existing model outputs. These methods do not have equivalent information or computation budgets.

## Fixed candidates and selection

The stem seeds are **8201, 8202, and 8203**. Width 32, two layers, initialization, and body perturbation are unchanged from the qualified HCSN port. Mean-pooled hidden features plus an intercept give readout width 33. The original head uses centered-log-probability ridge fitting, unnormalized ridge 0.01, and target probabilities 0.9 for the correct class and 0.1/9 otherwise.

There are **21 candidates per seed**: original body/head reference; changed body with unchanged head; supervised refit; and, for each of 32 and 400 anchors, one legacy unregularized repair, two ridge-only repairs, two budget-only repairs, and four combined repairs. Ridge multipliers 0.0001 and 0.01 multiply `trace(H1.T @ H1)/(n*33)`. Budget fractions 0.25 and 1.0 multiply the Frobenius norm of the class-centered base head. Row weights are 1/n, the feature metric is identity, and compute/storage are float64.

Calibration minimizes mean forward KL plus one quarter of its upper-20% mean: exactly 200 of 1,000 rows. Tie breaking uses score rounded to 12 decimals, centered update norm rounded to 12 decimals, then identifier. Separate selections are sealed for the 32-anchor family, the 400-anchor family, and their union. Each has the unchanged-head changed-body fallback. The original body/head is excluded because it violates the changed-body constraint. Supervised refit is separately reported and excluded from label-free repair selection. Numerical failures remain recorded and become ineligible; they never trigger new hyperparameters.

## Two stages

`run_stage1.py` verifies frozen source identities, qualifies the HCSN port against the fixed scalar RK4 reference, and permits only training-file downloads. It stores all candidates and checkpoints. `SELECTION_MANIFEST.json` is written last, binding candidate reports, checkpoint hashes, and selected identifiers. Test roles are rejected before any network request.

`run_stage2.py` requires a separately verified selection-manifest SHA256. It verifies every checkpoint, field, selected identifier, and source/protocol identity before requesting test images or labels. It then scores fixed fields without calling a fitting or transport solver or selecting from test outcomes. An objective reported on test data is only a diagnostic.

Use the source identity published in `BUNDLE_INFO.json`:

```bash
python run_stage1.py --source-manifest-sha256 SOURCE_HASH_FROM_FREEZE
python run_stage2.py --source-manifest-sha256 SOURCE_HASH_FROM_FREEZE \
  --selection-sha256 VERIFIED_STAGE1_SELECTION_HASH
```

Collect and independently verify the stage-1 manifest and checkpoint hashes between commands. Each stage fits the existing HeptaRuntime 600-second CPU profile, with one BLAS thread. Use only a new task-owned runtime. Unchanged retries use fresh output directories to preserve earlier outcomes and costs; stage 2 can point `--selection-manifest` at the original sealed output.

## Metrics and scope

Report every candidate's accuracy, mean NLL, paired mean delta NLL against the original model, upper-20% paired delta NLL, forward KL, and prediction disagreement. The test tail contains exactly 2,000 of 10,000 rows. Preserve norms, all-400 protection residuals, singular values, solver diagnostics, time/CPU/memory, input hashes, and access events.

Predeclared comparisons are the 32-anchor selection against legacy exact-32, the 400-anchor selection against legacy projected-400, and the global selection against the unchanged-head changed-body and supervised comparators. Report all seeds individually. The shared test rows across three seeds are not 30,000 independent examples. No test outcome permits revising the protocol or candidates.

`check_protocol_contract.py` uses synthetic data only to check preprocessing, disjoint partitions, KL and exact-tail calculations, selection exclusions, family filtering, rejection of nonfinite metrics, and the test-data network gate. RK4 qualification and numerical KKT/budget diagnostics retain their stated numerical scope. They do not prove population retention, independent-model alignment, decentralized speedup, or interval-certified arithmetic.

Sources: [official Fashion-MNIST repository](https://github.com/zalandoresearch/fashion-mnist), [Xiao, Rasul and Vollgraf, 2017](https://arxiv.org/abs/1708.07747v2), and [TensorFlow Datasets checksum metadata](https://raw.githubusercontent.com/tensorflow/datasets/master/tensorflow_datasets/url_checksums/fashion_mnist.txt).
