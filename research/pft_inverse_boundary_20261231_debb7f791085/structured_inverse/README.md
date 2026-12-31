# Structured inverse for the fixed clean_d2 target

This stage preserves one executed structured candidate and its complete raw result. It reduces the frozen seven-observation ClosedHX problem to a three-variable F inverse, a monotone G/R equation, a 3-by-3 linear elimination, and a final scalar r equation. The derivation is in [hcsn_structural_inverse_reduction.md](hcsn_structural_inverse_reduction.md).

The candidate passed the original strict seven-observation endpoint gate once: standardized root-distance upper bound 2.2562517192767865e-15, below the common 1e-10 limit. Complete owned-child cost was 1.102200 CPU seconds, 1.131408780 wall seconds and 18956 KiB peak RSS. There was one strict point evaluation; candidate work additionally used 616 scalar CDF calls.

## Preserved execution and acceptance

- `solve_clean_d2.py`, `run_once.py`, `PROTOCOL.md` and `SOURCE_FREEZE.json` are byte-identical to the executed records. The protocol's “awaiting independent review” heading preserves its pre-execution state; independent review was subsequently completed and the single recorded run executed.
- The candidate's high-precision scalar computations are proposals. Acceptance uses the unchanged strict observer, all seven original observations, the full original A, the radius-1e-5 box and the exact 2^-48 stored grid.
- Exact rational interval arithmetic checks transformed residual / (1 - 3/10) <= 1e-10. No internal scalar residual substitutes for that final gate.
- `STRUCTURED_EVIDENCE.zip` preserves four files at their original `analysis/structured_inverse/result/` paths: result JSON, owned-child resource receipt, stdout and stderr. Each archived byte matches the original.
- The Fraction-only endpoint review is published in [../synchronous_comparison/method_endpoint_review/](../synchronous_comparison/method_endpoint_review/). It reads retained endpoints and identities without importing a graph or generating a candidate.

## Shared source and exact reproduction layout

The scientific graph is fixed to `020b83f3208b06d1413e1da5642c6003ea6dd35f`. The original 33-file HCSN package is preserved at `2da669945b4c58f18825242166d84dc0fb23ea94`, under `research/pft_stable_transport_20261230_9712/hcsn_async_baseline_colab_v1`. It supplies the original `fixture_root`, strict observer, exact codec, DESIGN and target files.

Execution sources deliberately retain their recorded recovery paths. In an isolated Linux environment with Python 3.12 and mpmath 1.3.0, materialize that original package at `/tmp/pft-debb7f791085/prior/PFT_HCSN_Async_Prepared_Source_V1`; place these four execution files at `/tmp/pft-debb7f791085/analysis/structured_inverse`. Restore the published binary-q result at `/tmp/pft-debb7f791085/analysis/q_binary_recheck/result/BINARY_Q_RESULT.json` from [../binary_q/BINARY_Q_EVIDENCE.zip](../binary_q/BINARY_Q_EVIDENCE.zip). `SOURCE_FREEZE.json` specifies every required dependency byte length and SHA-256.

To make a new numerical execution, retain the published result elsewhere and invoke `run_once.py` only when its `result` directory is absent. Every new execution must keep its own complete receipt and failure outputs. This publication step ran no numerical experiment and does not assign the historical timing to a future run.

## Cost and scope

The shared binary-q setup was a separate single execution: 5.378357 child CPU seconds and 5.777305095 wall seconds. Both this method and the synchronous comparison reuse its same center intervals. Adding the measured setup and method costs gives 6.480557 CPU seconds and 6.908713875 wall seconds; these are sums of separate recorded runs, not a newly measured cold-start latency.

The matched synchronous fixed-A method used two strict observations and less total child CPU: 0.905547 seconds. The structured method therefore did **not** beat the synchronous method in this single run. Its smaller final root bound does not change the common acceptance threshold.

For this target, the G/R root lies at the original center: the G stage checked its bracket endpoints and center residual, without a nontrivial G Newton update. Each method ran once. These observations establish neither a stable speed ratio, physical decentralized training, general LLM weight identification, nor useful task retention. The comparison and exact source identities are in [../synchronous_comparison/local_method_comparison.md](../synchronous_comparison/local_method_comparison.md).

