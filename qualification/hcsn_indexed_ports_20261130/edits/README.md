# Closed-form representation and readout editing for handwritten class addition

The stochastic-liquidation unit has continuation equity E(V) = V − 2 + 1/V and discounted unit first-passage loss H(V) = 1/V at V > 1, continued by E = 0 and H = 1 at V ≤ 1. It is the exact perpetual affine-flow submodel with interest .05, drift .01, squared volatility .06, carrying flow .04 V − .10, negative indicial root −1 and endogenous default barrier 1. All features here are compact static image summaries. This experiment addresses the editing of a compact encoder. Raw event trains, renewal dynamics, general rollover debt and long-context inference are separate empirical questions.

## Experiment and evidence

Each of 12 seeds is used in both directions of the 0–4 / 5–9 class split. A parent is trained by ridge on base classes. The edit sees 16 new examples from each of five classes and 8 old anchor images per base class, with old targets supplied by the parent. Held-out scores compete across all ten classes. A seed changes training sampling and initialization. The common test images and the reversed folds generate dependent observations.

The initial experiment uses the 1,797 Optical Digits examples distributed with scikit-learn, reserving the final 30% of each class by source order, 545 images in all, without exact-image duplication. For the external protocols, use the official UCI 3,823/1,797 writer-independent split and the official MNIST 60,000/10,000 split. The parent uses up to 400 examples per base class. MNIST is reduced to 8×8 by exact area-weighted averaging; its global multiplicative factor cancels during normalization. All old inputs are normalized by training-parent statistics.

For random-bank and jointly trained models use 64 bank units, bounded log-margin z = 1.3 tanh(xW), and the two channel outputs at V = exp(z). A two-sided ReLU comparator has the same bank and output width. Analytic frozen and conjugate-gradient head edits minimize the same convex target fitting plus 0.5 readout-drift penalty (the entire objective is divided by two). The joint 200-iteration L-BFGS run also optimizes the bank with exact chain-rule gradients and a bank-drift penalty of 0.5. Its optimization budget is binding. Optimizer benchmarking includes normalization of edit inputs, parent anchor targets, feature extraction and parameter updates from an available parent, and excludes common data load and evaluation; framework and hardware are relevant to these small timings.

The fixed-width supervised edit computes 45 pairwise Fisher directions from class means and within-class covariance with diagonal shrinkage 0.25, preserving 19 parent channels. Fit a new ridge head to incoming targets and anchor outputs. The residual variant puts this bank beside the retained parent, which increases inference cost. The ordinary regularized LDA comparator uses equal priors, true new labels and the parent's top-ranked old labels from the same anchors.

## Exact linear transport

For any scalar discriminant score s, drive a cell with V = exp(asinh(s)). Its analytic output p(s) = E(V)/2 + 1 − H(V) is zero for s ≤ 0. For s > 0 it equals (V − 1/V)/2 = s. A two-cell pair with opposite log-margins outputs p(s) − p(−s) = s for every real s. Twenty cells reproduce all ten LDA scores. Local class means and covariance provide all deployed parameters. This is an exact realization of a supervised linear classifier; consequently any gain it shares with bare LDA has no distinctive nonlinear or temporal interpretation.

## First independent CPU run

| Corpus | Edit | Held-out new accuracy | Held-out old accuracy |
|---|---|---:|---:|
| UCI official | Frozen price head | 84.20% | 76.17% |
| UCI official | Joint BP | 88.39% | 83.92% |
| UCI official | Reformed bank, same width | 88.40% | 78.06% |
| UCI official | Residual bank | 87.59% | 82.45% |
| UCI official | LDA and its exact bipolar realization | 90.79% | 85.47% |
| MNIST official | Frozen price head | 74.36% | 58.10% |
| MNIST official | Joint BP | 79.55% | 66.99% |
| MNIST official | Reformed bank, same width | 77.98% | 60.97% |
| MNIST official | Residual bank | 76.48% | 67.78% |
| MNIST official | LDA and its exact bipolar realization | 79.72% | 70.79% |

On the original 545-image test, the frozen direct solve was 11.81 times faster in paired CPU median than its same-objective iterative solve, with identical argmax predictions. The frozen head missed the joint model's simultaneous 1 percentage-point quality margin in every one of 24 fits. On UCI and MNIST official splits the exact bipolar LDA attained this margin in 16 and 14 fits, respectively. Its maximum difference from the ordinary discriminant was 2.84e−14 and 4.26e−14; every argmax was identical. Some fits lost substantial old-class accuracy. Lookup the independent rerun's own hardware-dependent timing, raw records, and numerical tolerances separately.

## Reproduction

The UCI archive is available from https://archive.ics.uci.edu/static/public/80/optical+recognition+of+handwritten+digits.zip under the local name optdigits.zip. MNIST's four IDX gzip files are available under https://storage.googleapis.com/cvdf-datasets/mnist/. The CPU runner verifies all five SHA-256s, uses NumPy and SciPy, and writes cpu_results.json. Run OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python cpu_replay.py from the data directory. The float64 CPU runner is a reconstruction from the original formulas and choices after the original local execution environment became unavailable. Small optimizer-dependent differences in a budget-limited joint fit should be reported.

The CUDA source uses PyTorch and the installed scikit-learn digits data offline. It measures three label budgets and four checkpointed end-to-end joint Adam updates with a common available parent. Each update's clock includes GPU synchronization and excludes test scoring, shared data transfer and original parent training. Its claims require the original cloud run's device and artifact receipts.

Related published methods cover low-curvature capability preservation (CrispEdit, ICML 2026, https://proceedings.mlr.press/v306/ikram26a.html), exact recursive least-squares layer editing (RLSEdit, IJCAI 2026, https://ijcai.org/proceedings/2026/265) and compression after adapter acquisition (LadderEdit, EMNLP 2026, https://aclanthology.org/2026.emnlp-main.1261/).
