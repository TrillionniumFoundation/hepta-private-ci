All five sealed seed executions completed once and reached the original stationarity criterion after publication in e55140041978c97454b0ba0d66f7b6b833e97850. The candidate, pre-seal qualifications and original failed audit are retained.

# Saved phase body: completed five-seed head refit

This experiment diagnoses the fixed 60-update phase pilot after all five original seeds and their development scores were observed. It fixes each saved final joint body and its six saved Call/Risk features. One regularized softmax head is solved for each seed using the unchanged CE/Newton implementation.

## Fixed problem

For seed `s`, let `F_s` be its saved `phase_joint_fit_features`, `mu_s,sigma_s` its **original initial-fit** statistics, and `W0_s` its original random head. The design is `Z_s=[(F_s-mu_s)/sigma_s,1]`, including the original population-standard-deviation floor. The sole new optimization is

```text
min_W sum_i CE(Z_s[i] @ W, y_i) + 0.5 * ||W - W0_s||_F^2.
```

The prior and starting head are the original W0. The existing solver starts at that prior and uses its original maximum 30 iterations, stationarity tolerance and Armijo settings. The saved body is never evaluated or differentiated, and its 30 coordinates remain fixed. Original body training remains part of the experiment's total cost.

Three endpoints are retained: the saved joint60 endpoint, the new head refit on the same body, and the saved frozen-CE head on the original initial body. The primary comparison isolates head optimization on identical features, scaling and prior. The secondary comparison involves bodies with different training histories.

The fixed body penalty from the original joint objective is constant in this new optimization and is recorded separately. Strong convexity with lambda=1 gives `f(W)-f(W*) <= ||grad f(W)||^2/2`. Thus a stationary refit should not exceed the saved feasible joint head's penalized fit objective beyond that residual allowance and floating-point tolerance. There is no corresponding development guarantee.

## Evidence and exposure

The protocol pins all five original PHASE_SEED ZIP hashes, the original phase commit/protocol, qualified code, the independent five-seed audit, and the selected physics replay. Startup verifies the exact four-member saved archive and its payload/source/data identities. Retained arrays have individual shape, dtype and SHA records before and after fitting.

All five original development results, the saved-state diagnostic and the history probe were known before this candidate. These are exploratory comparisons on an exposed development split. No seed, hyperparameter, endpoint or warm start is selected by development performance.

Development arrays are already inside the original artifact and may be read for identity checks at startup. Only the 128 fit features and fit labels enter the head solver. New development logits and metrics are computed after this seed's sole new fit endpoint is locked.

## Execution guard

The sealed runner enforces the original execution guard: `run_seed.py` requires protocol status `sealed_before_new_fitting`, an explicit matching protocol digest and frozen commit, and the selected environment identity. Root reviewed and published the sealed protocol before authorizing the five distinct request IDs. All five seeds ran serially once. Failed, partial and nonstationary outcomes remain visible; there is no automatic scientific retry.

The fixed experiment used the same task-owned ROG CPU environment as the original phase pilot, one BLAS thread, a 600-second outer ceiling, 555-second science deadline and 45-second artifact reserve. This is small fixed-feature algebra; its incremental timing cannot stand for full model training or be compared directly with earlier Colab timings.

The retained runner interface is:

```text
python -B tools/hcsn/fixed_upper_phase_head_refit_20261222/run_seed.py
  --seed 11
  --out <new-seed-output-directory>
  --protocol-sha256 <sealed-protocol-sha256>
  --frozen-commit <published-commit>
  --environment-id rog-python3.14.4-numpy2.3.5-scipy1.16.3-blas1
```

The outer artifact is `PHASE_HEAD_REFIT_SEED_11.zip` with exactly `RESULTS.json`, `TRACE.json`, `PARAMETERS.npz` and `OUTPUTS.npz`. Full Newton states, gradients, directions, all Armijo trials, counters and partial accepted heads are retained.

## Candidate validation

`qualify_candidate.py` checks the joint-feature selection, unchanged original statistics, original W0 prior, independent log-sum-exp objective and four directional gradient/Hessian checks on synthetic arrays. It also confirms that the candidate status rejects real fitting before loading an original artifact. It performs no Newton optimization, neural forward, neural reverse, real-data read or parameter update.

This head-only convex diagnostic does not replace the neural BP already used to obtain the fixed bodies. It establishes no multimodal, Transformer, encoder, energy or end-to-end training-time advantage.

## Completed results

| Seed | Saved joint correct / 256 | Refit correct / 256 | Refit development CE | Initial-body frozen CE correct / 256 |
| --- | ---: | ---: | ---: | ---: |
| 11 | 63 | 67 | 1.773635442 | 79 |
| 29 | 108 | 136 | 1.400874040 | 103 |
| 47 | 86 | 90 | 3.514835236 | 102 |
| 71 | 47 | 66 | 2.180460042 | 90 |
| 101 | 102 | 135 | 1.487776622 | 118 |

Mean development accuracy is 0.3859375 (sample SD 0.13614276); mean CE is 2.07151628. Relative to the saved joint head, accuracy improves by 0.06875 on average, while CE worsens by 0.04272048. Relative to the initial-body frozen CE endpoint, mean accuracy improves by only 0.0015625 and CE worsens by 0.35503275. All five fit CEs improve against their saved joint endpoints. Seed 47's adverse development CE is retained.

The [combined verification](results/COMBINED_VERIFICATION_FIVE_HEAD_REFIT_SEEDS.json) includes all five seeds and preserves the original 1,908 checks with one failed comparison of two low-precision residual statistics. Seven [precision checks](results/RESIDUAL_PRECISION_REVIEW.json) resolve only that named discrepancy: the original source statistic is reproduced bitwise and independent 80/120-digit covariance HVPs pass the unchanged 1e-10 residual criterion. No science, linear solve, or optimization was repeated for this resolution.

Mean head optimization time was 0.002885712 seconds on the declared ROG environment. This incremental window excludes the earlier body learning and feature work. Original joint optimization, all-arm envelope, source validation and new refit envelope are retained separately in the combined report. These observations diagnose an unfinished head optimizer; they do not establish stable development improvement or an end-to-end speed advantage.
