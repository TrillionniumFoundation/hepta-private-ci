# Independent pre-fit review

An independent research agent reviewed the actual runner, QR implementation,
tests, protocol and imported source closure before fitting or fresh evaluation.
It verified that the implementation uses augmented QR, a single n*lambda
penalty, an unpenalized last-coordinate intercept, the same cutoff, per-lambda
comparisons, actual FP32 feature replay and candidate serialization before fresh
data. All seven imported project modules are covered by the eleven source pins.

The review found and corrected a coordinate identity omission: identical parameter
arrays alone do not identify a feature map. The identity now includes architecture,
feature schema, source commit, actual backend/model hashes and the source-closure
seal, as well as parameter, normalizer and target identities.

Before running, the runner also recorded SciPy version, added fair packed payload
counts for both normal equations and QR, and refused repeat evaluation into a
directory that already has a fresh-data access marker. The reviewer found no
remaining mathematical blocker to this bounded experiment.

Interpretation: reference-SVD recomputation and error diagnostics are included in
total wall/CPU time, not individually amortized. Solver-only timing cannot support
a complete-system speedup. L-BFGS is a frozen-head gradient baseline. The four
contributors are simulated non-IID shards, not authenticated real users.
