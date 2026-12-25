# Frozen-feature weight-space compilation versus gradient readout fitting

This evidence bundle closes a concrete comparison gap in the latest frozen
MHEALTH readout study. On exactly the same cached fit/validation information, it
compares direct ridge/SVD and pooled-covariance shrinkage-LDA compilation with
cross-entropy gradient optimization. It then closes the initial CE iteration-limit
confound by uniformly continuing every CE candidate under a second frozen plan.

**Result:** direct compilation is useful, inexpensive, and representation-dependent.
It does not universally dominate a well-solved CE head. The uniform CE continuation
does not change the central comparison. This is a historically exposed exploratory
task, not a fresh-blind benchmark or a private trading/NDU result. No encoder was
run or trained in either new experiment.

## Fixed scope

The panel includes all 12 original step-zero frozen encoders, all seeds 65003,
65017 and 65029, and both native and the original fixed projected32 features.
There are 72 logical representations and 69 distinct representations because
Transformer's native 32-dimensional features alias projected32. Fit/validation/test
contain 1845/275/550 rows and 12 classes. Every arm and seed is retained.

Each method has exactly three preregistered candidates. Ridge and CE use
lambda=(0.001*d/108)*[0.1,1,10], with mean per-example losses and unpenalized bias.
Ridge minimizes one-hot MSE; CE minimizes multiclass log loss. Matching numerical
lambda does not match their loss units. LDA uses alpha=[0.01,0.1,1] and
Sigma_alpha=(1-alpha)*Sigma_within+alpha*trace(Sigma_within)/d*I. It compiles
empirical Gaussian discriminants directly into the same affine-head format.

Validation selection is correct count, macro-F1, smaller raw weight norm, then
menu order. Equal menu cardinality is not equal optimal HPO. Every selection and
parameter-file digest was sealed before a separate process opened test arrays.
The full test history remains disclosed; sealing does not retroactively make it
blind. No temperature fitting or test-guided checkpoint selection was performed.

## Main quality findings

Three-seed mean test accuracy, with CE continued at the **fixed v1-selected lambda**:

| Native encoder | Ridge | LDA | Continued CE |
|---|---:|---:|---:|
| PRICE fixed resting | 68.364% | 66.485% | 64.848% |
| PHASE fixed resting | 66.424% | 70.182% | 70.909% |
| GRU | 67.030% | 74.182% | 73.758% |
| Transformer | 58.242% | 69.879% | 70.000% |
| CfC t=0.1 | 64.424% | 70.000% | 66.545% |

All 24 arm/mode groups, including losses, appear in
[the complete accuracy table](results/accuracy_table.md) and
[the full summary CSV](results/all_24_groups_summary.csv). The CSV also includes
macro-F1, fixed-T=1 NLL/Brier, and descriptive three-seed standard deviations.
Ridge scores are not fitted probabilities; LDA often has worse NLL despite a
competitive argmax. A classification gain is not a calibrated-belief or utility gain.

![All fixed representation groups](readout_accuracy_differences.svg)

Across the 69 distinct representations, LDA has higher/equal/lower test accuracy
than continued CE in 27/3/39 cases; ridge does so in 16/1/52. These are descriptive
comparisons on correlated models and repeated test examples, not independent
trials or significance claims. No method was selected after seeing these test wins.

## The CE stopping confound was tested directly

V1 contained 621 candidates: 207 per method. Of 207 CE candidates, 93 reached the
200-iteration limit, including 40 of 69 validation-selected heads. V2 therefore
continued **all 207 candidates**, including prior solver successes, from saved
parameters. Its raw objective, lambda, data and fit-only coordinate map were
unchanged. L-BFGS history was restarted because it was not preserved by v1.

V2 allowed at most 2000 total accepted iterations per candidate, gtol=1e-8,
ftol=1e-15 and a 600-second process cap. It completed in 16.137 seconds:

- 207/207 solver successes, zero fallbacks, and no iteration-cap hit;
- 40,719 additional accepted iterations and 43,466 objective/gradient evaluations;
- maximum cumulative iterations 999;
- 206 stops by projected-gradient tolerance and one by relative objective change;
- maximum coordinate gradient infinity norm 1.109e-8, raw gradient 2.282e-8;
- every objective decreased; the largest reduction was only 2.55725e-4.

The primary comparison kept each v1-selected lambda fixed. Across 69*550 repeated
model/example predictions, 48 predictions changed: 14 corrected an error, 14
introduced an error, and 20 changed between incorrect classes. Total correct
predictions were unchanged. Individual three-seed group mean changes were at most
0.1213 percentage points. The separately disclosed secondary validation selection
changed lambda in only two of 69 representations.

Small numerical gradients and a solver-success flag are not claimed as a formal
global optimality-gap proof. The numerical convergence and iteration-censoring
evidence are sufficient to reject the explanation that the observed large quality
differences merely arise from the original 200-step cap.

## Measured computation

ROG CPU, one BLAS thread, Python 3.14.4, NumPy 2.3.5, SciPy 1.16.3. Existing frozen
features made a GPU allocation or feature transfer more expensive than this small
task. A no-research-data synthetic timing probe was recorded before this choice.

| Component | Measured wall seconds |
|---|---:|
| All 207 ridge candidates, including 69 shared SVDs | 0.233715 |
| All 207 LDA candidates, including 69 shared eigendecompositions | 0.052426 |
| All 207 initial CE candidates and objective/gradient checks | 10.464517 |
| V1 complete fit, checks, selection, output and seal | 11.968188 |
| All 207 CE continuations and checks | 15.201500 |
| V2 complete fit, checks, selection, output and seal | 16.136723 |
| V1 / V2 sealed test stages | 0.312127 / 0.376026 |
| V1 / V2 independent arithmetic audits | 2.010434 / 1.325232 |

Shared I/O, selection and serialization are separately recorded in the receipts;
the per-method times are not end-to-end system speedups. These numbers exclude
prior encoder/cache construction, agent development time and cloud experiments
from the separate SCAN study. No cloud allocation, encoder forward, or encoder
backward was made for this readout comparison.

## Independent verification

The prior 144-endpoint study was independently checked from 1108 physical NPY
files before the new plan was locked. The v1 audit then independently recomputed
all 621 fit and 621 validation metrics, all 207 selected test heads, 207 ridge
normal equations, 207 LDA systems and 207 CE objectives/gradients. V2 independently
checked all 207 continued candidates, 40,719 accepted-iteration records, 71 distinct
selected test heads and 138 primary/secondary role rows. Both audits found zero
classification mismatches. Maximum v1/v2 reconstructed-test-score normalized
errors were 3.725e-15 / 1.709e-15.

The offline repository verifier checks artifact hashes, executed-source identities,
candidate/selection counts, objective and stopping records, every published table
row, aliases, and paired continuation counts:

```sh
python qualification/wsp_frozen_readout_comparison_20261204/verify_evidence.py
```

The original SHA-bound runtime scripts and post-execution audit scripts are
preserved byte-for-byte. They are research records with explicit owner-host input
paths, not a production API. Do not rerun them into their existing immutable output
directories. Strict numerical replay uses the retained original caches and array
digests; a new fit needs a new experiment identity and output directory.

## Artifact identities and limits

V1 plan: `26967eb911a23846d0b5a7cdfbc4e900704cc93a4f84665f0cc5423f3ea5346d`.
V1 all-selection seal: `945a88c397dea983c15c3581f2a0520431b38e9fb188e4719ad81571812ad116`.
V2 plan: `df6018777ff48edd24a6f91a3856616d7f34e5d5bd4b3bd5dc94be84e37369be`.
V2 all-selection seal: `55e63d5ccd03fe90dcb8281f795f549c821328d3cc5de028dfb99457e5e61cc9`.

Original full result files, candidate weights, test scores, and iteration arrays
remain on the user's ROG host under two separately owned experiment roots. Their
exact paths, sizes and SHA-256 identities are listed in the result manifests.
This Git deposit contains complete plans, executed/audit sources, all candidate
scalar metrics, all selected test rows, audit evidence, and receipts. It does not
copy NPY/NPZ arrays or any private pocket4 data.

Scope is cached float64 affine evaluation. This experiment does not establish
F32/GPU encoder equivalence, legal LoRA/profile admission, unseen trading quality,
Belief calibration, or NDU improvement. Native and projected32 dimensions differ;
the fixed random projection is one controlled representation restriction, not a
claim about all possible learned 32-dimensional representations. The source
encoders remain the original frozen step-zero panel.

The main engineering implication is narrow and useful: a weight-space agent can
enumerate mathematically structured head candidates, validate them with matched
information, and avoid repeatedly training an unchanged encoder. Choosing among
different statistical objectives still requires empirical validation and the
actual downstream value objective.
