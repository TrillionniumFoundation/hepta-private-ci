# DeepAFL residual representation and client partition study

## Outcome

This bounded experiment reproduces DeepAFL's ridge and sandwiched least-squares equations on real handwritten digits. It confirms that the analytic residual network can be rebuilt from label-skewed client sufficient statistics with the same predictions as the centralized version. On this fixed task, its classification gain over a frozen-feature ridge head is small, while the same architecture trained by backpropagation performs better.

| Fixed model seed | Frozen-feature ridge | Two analytic residual layers | Same architecture, backpropagation |
| --- | ---: | ---: | ---: |
| 17 | 314/360 = 87.22% | 314/360 = 87.22% | 329/360 = 91.39% |
| 43 | 324/360 = 90.00% | 325/360 = 90.28% | 332/360 = 92.22% |

The chosen BP configurations both reached the preregistered 300-iteration limit. Their gradients had not reached the requested tolerance. These are fixed-budget results, not a claim about a converged BP optimum. Across the complete 18-configuration BP grid, 12 converged and 6 reached the limit; all outcomes remain in `results/report.json`. No solver exceptions occurred. After seeing the test results, no settings, seeds, model choices, or optimization budgets were changed.

This result supports analytic aggregation and gradient-free representation updates. It does not support replacing BP across all models, equivalent-quality acceleration, automatic gains from adding clients, or a completed decentralized foundation model.

## Exact scope and primary sources

The method source is [DeepAFL, ICLR 2026 proceedings](https://proceedings.iclr.cc/paper_files/paper/2026/hash/6246f93ebf4f2d76ad2bcb3158220d34-Abstract-Conference.html), specifically [paper equations (5), (8), and (9)](https://proceedings.iclr.cc/paper_files/paper/2026/file/6246f93ebf4f2d76ad2bcb3158220d34-Paper-Conference.pdf). The official implementation was read at [commit 3b4662251fed069cd74eb1118d11a82e834e2e32](https://github.com/tangent-heng/DeepAFL/tree/3b4662251fed069cd74eb1118d11a82e834e2e32), including `federated_entity/deep_afl.py`, `client.py`, and `server.py`.

This is an independent equation-level implementation. The original study uses a frozen pretrained image backbone and substantially different benchmark settings. Here the input is the 64 raw pixel values of [scikit-learn's digits dataset](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html), standardized using training samples only. There is no pretrained backbone. The initial and residual feature maps use tanh and have no biases. This corresponds to the displayed mathematical feature map, while the official PyTorch `Linear` modules include biases. The primary-source implementation also hardcodes tanh for its initial projection even when a different residual activation is selected.

The resulting experiment must not be described as reproduction of the paper's headline accuracy, resource claims, or full federated deployment.

## Frozen design

`study.py` writes `protocol.json` before loading the dataset or computing any candidate. Its source hash is included in the final record. The exact realized split is stored in `split.json`.

- Training/validation/test sizes: 1,077 / 360 / 360, stratified.
- Split seeds: test split 8128, then validation split 8129; both are fixed in the sealed source.
- Model seeds: 17 and 43.
- Initial features: 32 tanh units, fixed random matrix from 64 inputs.
- Two residual blocks: each has a fixed 32-to-24 random map and a learned 24-to-32 matrix.
- Final head: 32-to-10 linear prediction, one-hot MSE targets.
- Both residual methods have 1,856 learned inference parameters and 3,584 frozen map parameters. The ridge-only model has 320 learned parameters.
- Regularization candidates: lambda and gamma each in `{1, 10, 100}`; nine candidates per residual method and seed. Ridge uses three lambda candidates.
- Selection: largest validation accuracy, then smallest validation MSE, then smaller regularization values.
- BP uses manually implemented reverse-mode derivatives with L-BFGS-B; every candidate starts from zero residual matrices and the same corresponding ridge head. It jointly optimizes the final regularized MSE.
- Analytic fitting alternates exact ridge-head and residual-block solves. Its sequence of local objectives differs from BP's joint objective, even though the inference architecture and parameter counts match.

All selections and selected model hashes were written into `selection_lock.json` before the first test-feature transformation, inference, or scoring. This ordering is auditable in the code and file hashes; it is not an external timestamp service. Every final score is retained in `test_predictions.npz`.

## Analytic update and independent checks

For current features Phi, classifier W, fixed random map B, and labels Y, the implementation computes F = tanh(Phi B), R = Y - Phi W, and minimizes

`||R - F Omega W||_F^2 + gamma ||Omega||_F^2`.

Its normal equation is `A Omega C + gamma Omega = D`, with `A=F.T F`, `C=W W.T`, `D=F.T R W.T`. Diagonalizing the two symmetric matrices turns this into elementwise division by `a_i c_j + gamma`. The implementation then updates `Phi <- Phi + F Omega` and recomputes the classifier. Gamma is strictly positive in every candidate.

Checks completed:

| Check | Observed error |
| --- | ---: |
| Spectral residual solution versus a separately constructed Kronecker linear solve | 2.11e-15 maximum absolute difference |
| Manual BP gradient versus central finite differences over all 18 parameters of an independent tiny network | 2.11e-10 maximum absolute difference |
| Independent tiny residual normal equation | 9.02e-16 relative residual |
| Largest selected central residual normal-equation error | 5.43e-15 |
| Largest selected partitioned residual normal-equation error | 5.10e-15 |

The selected analytic subproblem objectives decrease at both layers for both seeds. This establishes correct solution of those local objectives. A local decrease does not imply monotone test accuracy or globally optimal deep-network weights.

## Client partition invariance and its cost

The same 1,077 training records are stably sorted by label and divided into 1, 2, 4, 8, or 16 disjoint, contiguous clients. Every layer first aggregates the current feature correlations, shares the same classifier, aggregates residual correlations, and applies the same learned residual update. The next layer's statistics are recomputed from the changed representation. Client label counts are saved for every partition.

Across all ten seed/client-count combinations, the maximum final parameter discrepancy from centralized fitting is 3.17e-15, the maximum test-score discrepancy is 2.67e-15, and there are zero differences in predicted test labels. This is a same-process simulation of federated algebra; it includes no independent hosts or network transport.

| Clients | Logical client uploads | Logical broadcasts |
| ---: | ---: | ---: |
| 1 | 53,760 bytes | 19,968 bytes |
| 2 | 107,520 bytes | 39,936 bytes |
| 4 | 215,040 bytes | 79,872 bytes |
| 8 | 430,080 bytes | 159,744 bytes |
| 16 | 860,160 bytes | 319,488 bytes |

These are dense float64 matrices for three classifier and two residual phases. Broadcast counts include delivery of each classifier and residual matrix to each client. They exclude the agreed random-feature seeds/maps, protocol framing, secure aggregation, retries, and coordinator selection. More clients with the same total data preserve accuracy here while increasing communication. No data-growth scaling law is established by this test.

## Measured local compute

The entire recorded run took 4.968 seconds wall time and 4.968 seconds process CPU time with numerical-library threads restricted to one. Python import time is outside this run timer. No GPU was used.

| Seed | Sum of nine analytic candidate fit times | Sum of nine BP candidate fit times | Selected analytic fit | Selected BP fit |
| --- | ---: | ---: | ---: | ---: |
| 17 | 0.0337 s | 2.3313 s | 0.00343 s | 0.6597 s |
| 43 | 0.0320 s | 2.4412 s | 0.00322 s | 0.6845 s |

These local adaptation times are descriptive. Candidate model quality differs, and the BP configurations have different stopping outcomes. The total experiment also includes validation, partition checks, model serialization, and final scoring. Ridge-only `fit_cost` additionally includes its small validation scoring operation; use overall and residual-method times for comparisons. These are neither WAN measurements nor a claim that this speed ratio applies to LLMs.

## Artifacts and reproduction

- `study.py`: independent implementation and frozen experimental design.
- `verify_artifacts.py`: fresh-process checkpoint, source-hash, record-hash, and split verification; all four selected models reproduce their recorded scores exactly.
- `run.log`: complete run output.
- `results/protocol.json`: design written before fitting.
- `results/split.json`: exact sample indices and full dataset-array hashes.
- `results/selection_lock.json`: candidate choices and model hashes written before test scoring.
- `results/report.json`: all candidate metrics, convergence/failure status, numerical checks, partitions, costs, and final metrics.
- `results/seed*_deepafl.npz`, `results/seed*_backprop.npz`: selected matrices, frozen maps, and scaler values.
- `results/test_predictions.npz`: all reported selected and partitioned test scores and labels.
- `results/verification.json`: fresh-process verification result.
- `THEORY.md`: observability, protected feature growth, and conditional-information criteria relevant to the Cell architecture.
- `MANIFEST.json`: file hashes for this deliverable.

The recorded environment is Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, and scikit-learn 1.8.0. A rerun must use a new output directory:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python study.py --output replay-results
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python verify_artifacts.py --output replay-results
```

The raw digits labels here are ordinary digit classes. There are no real user trajectories, external teacher agents, privacy guarantees, HIA execution, Chain acceptance, or proofs of helpful cross-user transfer in this study. Those remain separate integration and learning evaluations.
