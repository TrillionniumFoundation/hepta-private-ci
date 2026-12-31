# Matched synchronous comparison and endpoint review

This stage preserves one synchronous full-vector fixed-A execution and compares it with the retained local asynchronous and structured runs. All use the fixed clean_d2 target, radius-1e-5 box, exact 2^-48 grid, q = 3/10 and standardized root-distance limit 1e-10. Each method executed once.

| Method | Strict complete point evaluations | Complete child CPU seconds | Complete child wall seconds | Final root-distance bound |
|---|---:|---:|---:|---:|
| Local asynchronous recheck | 29 | 21.556816 | 26.447008529 | 2.2009087678650662e-14 |
| Synchronous fixed A | 2 | 0.905547 | 0.918913223 | 1.3529693199936147e-14 |
| Structured candidate | 1 | 1.102200 | 1.131408780 | 2.2562517192767865e-15 |

The structured method halves the new strict observation count relative to this synchronous method, but uses about 21.7% more complete child CPU in this run. Its candidate also uses 616 scalar CDF calls. The G/R root happens to lie at the original center, so this run does not exercise a nontrivial G Newton update. No statistical or cross-hardware speed claim is made.

## Preserved source, outputs and exact acceptance

`solve_clean_d2_sync.py`, `run_once.py`, `PROTOCOL.md` and `SOURCE_FREEZE.json` retain their executed bytes. The protocol's “awaiting root review” heading is the preserved pre-execution state; the source was subsequently reviewed and executed once.

Each synchronous update computes all seven coordinates from the same current state, rounds interval midpoints to the original exact grid, checks the whole rounding-error interval, and invokes the unchanged strict point observer once. Its returned observation vector is reused for the stopping test and next update. The complete original A is retained. Two full-vector updates reached the original residual / (1 - 3/10) gate. No BP, new q evaluation or old inverse solver was invoked.

`SYNCHRONOUS_EVIDENCE.zip` retains the four raw files under the original `analysis/synchronous_inverse/result/` layout, including complete owned-child accounting and stderr. `compare_local_methods.py`, `local_method_comparison.json` and the comparison prose preserve the aggregate analysis.

`method_endpoint_review/review_endpoints.py` is the exact executed independent standard-library review. It uses Fraction arithmetic to check both final stored points, seven observation intervals per method, original-A residuals, common tolerance, 48-bit grid and dependency/resource identities; it invokes no numerical graph, candidate or old test. Its raw result is `method_endpoint_review/ENDPOINT_REVIEW.json`. The published review prose changes one terminology choice only; original executed source and result bytes are unchanged.

## Shared source and reproduction layout

The scientific graph is fixed to `020b83f3208b06d1413e1da5642c6003ea6dd35f`. The original 33-file package is preserved at `2da669945b4c58f18825242166d84dc0fb23ea94`, under `research/pft_stable_transport_20261230_9712/hcsn_async_baseline_colab_v1`; it supplies the common `fixture_root`, DESIGN, target, codec and strict observer.

Execution and review files preserve their recorded paths. Use a separate Linux sandbox with Python 3.12 and mpmath 1.3.0 and restore this layout under `/tmp/pft-debb7f791085`:

| Published material | Original relative destination |
|---|---|
| Original 33-file package | `prior/PFT_HCSN_Async_Prepared_Source_V1/` |
| This stage's four execution files | `analysis/synchronous_inverse/` |
| Structured stage's four execution files | `analysis/structured_inverse/` |
| Binary-q evidence ZIP | Its stored `analysis/q_binary_recheck/result/` paths |
| This stage and structured stage evidence ZIPs | Their stored `analysis/.../result/` paths |
| Local asynchronous evidence ZIP | Its stored `hcsn_local_v2/.../result/` paths |
| Comparison source and JSON | `analysis/compare_local_methods.py`, `analysis/local_method_comparison.json` |
| Endpoint review source and raw result | `analysis/method_endpoint_review/` |

The dependency identities in both `SOURCE_FREEZE.json` files must match before a replay. Preserve published results outside any rerun destination. A new numerical run starts with an absent method `result` directory; a new review writes a separate result in its isolated restored layout. This packaging step executed neither one.

## Shared setup and limits

The original-binary whole-box q setup cost is reported separately: 5.378357 child CPU seconds and 5.777305095 wall seconds. Synchronous and structured methods reuse its exact center intervals; the unchanged asynchronous protocol performs its own center query and two diagnostics within its 29 strict points.

Adding the same measured setup to each method gives CPU sums of 26.935173 / 6.283904 / 6.480557 seconds for asynchronous / synchronous / structured. The corresponding wall sums are 32.224313624 / 6.696218318 / 6.908713875 seconds. These are arithmetic sums of distinct recorded jobs, not new cold-start measurements. The aggregate excludes preparation, qualification, derivation, review and other unmeasured surrounding work.

Seven asynchronous owners are logical owners on one physical worker. The published Colab baseline belongs to another execution/hardware record; the local method is an independent recheck, not the repository's first actual result. Complete details and exact pairwise endpoint distances are in [local_method_comparison.md](local_method_comparison.md) and [local_method_comparison.json](local_method_comparison.json).

