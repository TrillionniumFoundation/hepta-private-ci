# Exact binary interval contraction bound

This independent recheck closes the dependence on a printed decimal expansion in the previous HCSN whole-box bound. It evaluates the frozen analytical graph once at the center and once over the radius-1e-5 box, reads the original binary interval endpoints, and reconstructs the comparison with 3/10 using exact rational arithmetic.

The exact upper endpoint is

```
272470041061638372182473565050871759073378740336334559611469376493750236993378809
---------------------------------------------------------------------------------
948568795032094272909893509191171341133987714380927500611236528192824358010355712
```

Its decimal diagnostic is 0.28724331064719402558, strictly below 0.3. All declared domain checks and all 21 margin lower bounds passed. The complete owned child used 5.378357 CPU seconds and 5.777305 wall seconds. The run called neither an old solver nor a trajectory runner.

An independent Fraction-only peer reconstructed all 7 row bounds from 746 intervals, 1492 binary endpoints and 196 Hessian enclosures. This review imported no numerical graph and made no new graph evaluations. The result relies on the stated semantics of mpmath 1.3.0 interval arithmetic; it is not a formal verification of that library.

## Preserved evidence and reproduction

`BINARY_Q_EVIDENCE.zip` retains the exact output, complete child resource receipt, stdout/stderr and the independent rational reviews. Internal paths record the original experiment layout. The frozen source is the `fixture_root` inside the original 33-file HCSN package committed at `2da669945b4c58f18825242166d84dc0fb23ea94`, under `research/pft_stable_transport_20261230_9712/hcsn_async_baseline_colab_v1`; the scientific graph itself is pinned to `020b83f3208b06d1413e1da5642c6003ea6dd35f`.

Execution sources preserve their recorded absolute recovery path. Reproduce in an isolated Linux environment with Python 3.12 and mpmath 1.3.0, placing the original package at `/tmp/pft-debb7f791085/prior/PFT_HCSN_Async_Prepared_Source_V1`. Put these scripts at `/tmp/pft-debb7f791085/analysis/q_binary_recheck` and start `run_once.py` only with an absent `result` directory. Retain the published outputs elsewhere for comparison. Every new execution needs its own receipt; do not overwrite the recorded result or reuse its timing.

The sparse-preconditioner files prove a small perturbation bound only. No sparse-preconditioner trajectory or speedup is claimed.
