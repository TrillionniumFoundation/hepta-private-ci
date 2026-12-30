# Frozen coupled-credit qualification results

The complete predefined 1,152-row sweep passed all arithmetic and stability checks. Exact joint sensitivities equalled independent rational central differences in every coordinate. The intentionally incomplete diagonal methods sometimes increased the true loss, despite the fixed state transition being contractive. This closes the small reference-contract check; it does not establish a production recurrent learner or a performance advantage for Hepta.

## Provenance and execution

- Frozen source commit: `616e2c1794badfeca74f1a612eef00a3b04f12ad`.
- `FREEZE.json` SHA256: `52e42d62bfd48d49c482423fd0ace6640dac18c51fccb022375d858833a2e38a`.
- The parent workflow verified publication of that commit before authorizing this execution. The runner independently verified every frozen file against the working copy and that Git commit; it does not itself verify remote publication.
- Before freeze, only the two disclosed development sanity cases were run. The full sweep was executed once after freeze. No protocol or source changes were made after observing it.
- Command: `python3 -B qualification/cell-coupled-credit/coupled_credit.py execute --freeze-commit 616e2c1794badfeca74f1a612eef00a3b04f12ad --freeze-sha256 52e42d62bfd48d49c482423fd0ace6640dac18c51fccb022375d858833a2e38a`.
- Runtime: 9.355909942 wall seconds and 4.287346626 process CPU seconds. These are measurements of this small local reference execution, not projected HIA performance.

The result manifest hashes the unabridged `results/raw_rows.jsonl`, `results/summary.json`, and `results/counterexample.json`. A separate readback confirmed all hashes, the complete consecutive row IDs, every row check, and the aggregate loss-increase counts. No additional model or efficacy experiment was performed for that readback.

## Complete grid

The protocol crossed 32 lengths, four fixed input families, three theta pairs, and three targets. There were no dropped rows or qualification failures.

| Check | Observed result |
| --- | --- |
| Exact coupled gradient versus independent Fraction central difference | Equal in all 2,304 coordinates |
| Binary64 central difference | Passed in all rows; maximum absolute gradient error `4.220916949293496e-10` |
| State infinity bound | Passed in all 1,152 rows |
| Sensitivity infinity bound | Passed in all 1,152 rows |
| Readout sensitivity spectral bound | Passed in all 1,152 rows |
| Exact-gradient update at eta=1/4 | 1,067 strict decreases, 85 unchanged zero-gradient cases, zero increases |
| Predeclared analytic counterexample | Exact rational values matched |

The diagnostic outcome counts are exhaustive over this finite grid. They are not independent trials or estimated probabilities for arbitrary tasks, so no statistical confidence interval is attached.

| Method | Loss decreased | Loss unchanged | Loss increased | Rows with a reversed gradient coordinate |
| --- | ---: | ---: | ---: | ---: |
| Exact coupled sensitivity | 1,067 | 85 | 0 | 0 |
| Diagonal trace plus scalar broadcast | 819 | 85 | 248 | 671 |
| Diagonal trace with correct direct readout | 699 | 333 | 120 | 120 |

A reversed coordinate does not imply that the complete update increases loss: another coordinate can dominate the descent. For example, the broadcast method has 279 sign-reversal rows in `constant_opposed` and 144 in `quarter_turn`, yet neither family has a loss-increase row. Both counts are retained rather than treating sign disagreement and overall ascent as interchangeable endpoints.

| Input family, 288 rows each | Broadcast loss increases | Correct-readout diagonal loss increases | Exact loss increases |
| --- | ---: | ---: | ---: |
| First-cell impulse | 128 | 0 | 0 |
| Second-cell impulse | 120 | 120 | 0 |
| Constant opposed inputs | 0 | 0 | 0 |
| Quarter-turn inputs | 0 | 0 | 0 |

In the first-cell impulse family, the correct-readout diagonal method leaves all 288 losses unchanged, including 248 cases with a nonzero exact gradient. It cannot represent a parameter's effect through the other cell. In the second-cell impulse family, even the correct direct readout leaves 120 wrong-sign updates: recurrent paths can leave a cell and return to it, and a diagonal recurrence omits these paths too.

## Analytic case retained exactly

For the already declared two-step first-cell impulse with theta `(1,0)` and target zero, the output is `-3/8` and the original loss is `9/128`.

| Method | Gradient | Updated theta_1 at eta=1/4 | Exact loss change |
| --- | --- | --- | --- |
| Exact coupled | `(9/64, 0)` | `247/256` | `-40743/8388608` |
| Diagonal broadcast | `(-3/16, 0)` | `67/64` | `+3537/524288` |
| Diagonal with direct readout | `(0, 0)` | `1` | `0` |

The proof in `README.md` shows that the broadcast step increases loss for every positive step size in this case. The sweep verifies the implementation of that proof and the wider fixed grid; it does not discover or validate an unseen effect.

## Work accounting

The run performed 1,152 coupled-reference rollouts, 4,608 rational state-only finite-difference rollouts, 4,608 binary64 state-only finite-difference rollouts, and 3,456 post-update state-only evaluations. That is 13,824 trajectories and 228,096 state transitions. All three update methods and all finite-difference probes are included. This package did not execute native HIA, train a model, use a GPU, consume a holdout, or activate a production owner.

## Immediate HIA requirement

The next native recurrent-training increment needs a joint state-and-sensitivity step with a versioned contract for the forward state, directed coupling Jacobian, parameter Jacobian, and output derivative. A local eligibility buffer alone cannot claim exact coupled credit. It can remain an explicitly qualified approximation.

This package supplies the bounded two-cell reference and the fixed failure cases for that increment. The native implementation still must specify its fixed-point rounding points and accumulator bounds, compare its Jacobian and gradient errors with this exact reference, and bind derivative state to the same model/topology generation and committed trajectory as forward state. None of those native or owner-integration tasks is marked complete here.

## Repository storage and a clean reproduction

The complete raw JSONL is stored losslessly as `results/raw_rows.jsonl.gz`; `results/PACKAGING.json` binds its compressed and uncompressed hashes. Decompress it to recover the exact `raw_rows.jsonl` named by the execution manifest. No rows are omitted.

For a fresh execution, create a separate worktree at frozen source commit `616e2c1794badfeca74f1a612eef00a3b04f12ad` and run the command above there. The frozen runner deliberately refuses an existing results directory; do not remove or overwrite the retained results to rerun it.
