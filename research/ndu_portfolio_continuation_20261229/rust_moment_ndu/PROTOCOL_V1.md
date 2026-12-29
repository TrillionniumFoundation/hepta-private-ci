# Rust complete-variance implicit NDU qualification V1

Freeze source, profile list, input construction and tolerances before execution. This is a deterministic numerical qualification, with no training, parameter search or model selection. Preserve any failure and its source version.

## Source and build

The implementation is `codex-rs/hepta-bellman-operator/src/moment_ndu.rs`; its public exports are in `lib.rs`, unit tests in the dedicated sibling file, and the bounded line-protocol probe in `examples/moment_ndu_probe.rs`. Run repository `just fmt` before source freeze, then `just test -p codex-hepta-bellman-operator`, scoped `just fix -p codex-hepta-bellman-operator`, and build only this example. No new dependency or whole-workspace test is required. Linter edits affecting semantics require a new freeze and review; purely mechanical formatting is recorded. No test is rerun merely after fmt/fix.

Use a separate ROG candidate checkout, the existing exclusive Cargo target cache, at most 3 jobs/16GiB for compilation. The declared environment and actual executable SHA are recorded. Run qualification with 1 CPU affinity, single-thread BLAS, 512 MiB address-space limit and 30 s deadline. The frozen Python entry is `qualify.py`; use the existing ROG SciPy interpreter without mutating shared virtual environments. Colab has priority when normal admission and the same frozen executable can be accommodated; preserve the route receipt if the existing qualified ROG fallback is used.

## Cases and independent methods

Eight fixed profiles cover Δ=.1,.25,.5,1,2, nonlinear and linear H, zero and positive risk, βM=1, and a small M=1e−4 domain. Each profile has 8 deterministic laws and 24 seeded random laws, giving 256 base cases. Deterministic cases include all-zero/all-lower-bound values, equal masses at the range endpoints, zero-count atoms, both orientations of a 1/10⁹ atom, equal continuation values and small variance. Rewards are fixed within each declared interval. Random seed is2977; laws have 4/8/16 atoms and integer counts.

Independently form normalized probabilities and center the second moment in NumPy; solve the scalar equation with SciPy Brent using log(cosh(u)), distinct from the Rust small-value branch and bisection. Require maximum absolute root difference≤2e−12 and observed implicit residual≤2e−12. Report mean and variance differences, and all 256 rows. For 192 interior random laws, also query an uplifted law to test monotonicity and the C sup bound, and query both perturbations of one positive-mass coordinate for a centered derivative against the analytic complete-variance sensitivity. Require monotonicity and contraction violation≤2e−12 and derivative error≤2e−7. All 832 Rust rows, inputs, stderr, root statuses and zero/negative margins are retained.

The reference tolerances are numerical gates, not all-roundoff proof bounds. Count normalization, zero atoms and basis-free variance do not establish population accuracy for learned outcomes. `numerical_error_bound=None` remains authoritative. Results do not authorize ordinary Cell policy mutation or claim a general foundation model has been trained.

## Subsequent finite-MDP stage

The theorem in `THEORY_ZH.md` permits a separate finite stationary solver with cumulative work accounting. Its source, cases and independent fixed-policy enumeration will be frozen separately before any execution. This first qualification must not be reported as that later stage's success.
