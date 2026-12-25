# NDU common-clock covariance diagnostic: frozen protocol

Protocol date: 2026-12-18. Protocol version: 2.

## Source identity and purpose

- Source: `ndu_common_noise_calibration.py`, 210 lines.
- SHA-256: `896df468af140f2b319a0986246c1c7658ea49c9e99b4aa02144411d3366f01e`.
- Runtime dependencies: Python 3 and NumPy. The result records both versions and the source SHA-256.
- Result filename: `results.json`.
- Purpose: distinguish two declared Gaussian covariance laws that have identical endpoint covariance rates but different covariance under fractional allocation; quantify the resulting error in the optimal constant allocation.
- Scope: a synthetic model diagnostic. No natural-media generator is calibrated, no neural parameters are trained, and no dynamic unknown-law policy is certified.

## Execution and resource allocation

Run this exact source once in the hepta-runtime Colab CPU runtime, with Kaggle CPU as the authorized fallback if Colab cannot execute it:

```bash
python ndu_common_noise_calibration.py --output results.json
```

Use no GPU. Allocate one CPU worker to the task; cap the script subprocess at 60 seconds and its resident-memory allowance at 512 MiB through the runtime's normal task controls when available. These are requested ceilings, not measured consumption. The script has no network calls, subprocesses, persistent service, parameter search, or adaptive experiment loop. Normal runtime setup/import overhead is reported separately if it exceeds the experiment's limit.

The workload is fixed at 393,216 scalar output increments across six conditions and 1,376,256 standard-normal draws. It also evaluates two deterministic 20,001-point grids and one 2-by-2 covariance identity. Save execution status, stdout/stderr, source identity and `results.json`; record the actual runtime and peak memory if the runner exposes them.

## Models and fixed comparisons

Two channels receive allocation `u = (w, 1-w)`, with `0 <= w <= 1`. Parameters remain fixed:

| Quantity | Channel 1 | Channel 2 |
|---|---:|---:|
| Drift | 0.3 | 0.2 |
| Private diffusion standard deviation | 0.2 | 0.3 |
| Common-factor gain | 1 | -1 |
| Utility cost rate | 0.01 | 0.02 |

The risk coefficient is 1. The adjustment penalty is `0.15 * (w - 0.5)^2`, equivalent to `(kappa/2) * ||u-(0.5,0.5)||^2` with `kappa = 0.15`. Terminal horizon is 1 and terminal quality is the scalar generated state. The analysis optimizes the complete class of constant allocations on `[0,1]` for these known laws.

The simultaneous model has covariance rate

`A_sim(w) = 0.04*w + 0.09*(1-w) + (2*w-1)^2`.

The switching model has covariance rate

`A_switch(w) = 0.04*w + 0.09*(1-w) + 1`.

The common-factor increments in the switching model occur on disjoint deterministic execution intervals. Their independence follows from the declared physical Brownian model. The script is not inferring this law from a reused random seed.

The exact terminal certainty equivalent in each model is

`J(w) = 0.18 + 0.11*w - 0.15*(w-0.5)^2 - A(w)/2`.

The exact optimizers are `w_sim = 457/860` and `w_switch = 19/20`. The source compares these rational calculations with floating-point evaluation and the fixed dense grid; it also evaluates the other model's optimizer under the actual model to report wrong-clock loss.

## Sampling and confidence intervals

- RNG seed: `20261218`, one call to `numpy.random.default_rng`.
- Model order: `simultaneous`, then `switching`.
- Allocation order within each model: `0.0`, `0.5`, `1.0`.
- Independent samples per condition: `65536`.
- Frozen-condition duration: `0.05`.
- Variance estimator: unbiased sample variance of increments divided by duration, using `ddof=1`.
- Family error probability: `alpha=0.01` for the six variance intervals together.

For each Gaussian condition let `nu=65535` and `x=log(12/0.01)`. Laurent--Massart chi-square tail bounds give simultaneous coverage at least 0.99, by a union bound over the two tails of six variance statistics. Inverting the bounds yields

`[nu*A_hat/(nu+2*sqrt(nu*x)+2*x), nu*A_hat/(nu-2*sqrt(nu*x))]`.

The denominator in the lower chi-square bound is positive for this fixed sample count. No independence assumption across the six confidence intervals is needed for the union bound; within each condition the Gaussian sampling assumption is required.

For each model the fixed contrast is

`D = A(0.5) - (A(0)+A(1))/2`.

The true contrasts are `D_sim=-1` and `D_switch=0`. The source obtains a conservative interval for each contrast by interval propagation from the simultaneous variance intervals. It records truth coverage and whether zero is excluded. This diagnoses failure of an affine covariance law; a negative contrast alone does not identify every feature of an unknown physical model.

## Decision and retention rules

All comparisons, parameters, source bytes, sample counts, model order and seed are fixed before the sampling run. Preserve the result regardless of whether any sampled check is false. `all_realized_checks_pass=false`, a confidence interval missing its analytic truth, or an unexpected null rejection is an outcome to report and inspect, never a reason to change seed or repeat until success. A false check does not prevent collection or publication of the result artifact.

A startup or infrastructure failure may be retried with the identical source and seed through the normal runtime workflow. Keep each attempt's execution status and explain whether the script reached sampling or wrote a result. Any mathematical or implementation correction requires a new source hash and protocol revision, while preserving the old attempt. Do not silently replace the recorded experiment.

## Primary statistical reference

B. Laurent and P. Massart (2000), *Adaptive estimation of a quadratic functional by model selection*, Annals of Statistics 28(5), 1302--1338, Lemma 1 and its chi-square consequence. DOI: [10.1214/aos/1015957395](https://doi.org/10.1214/aos/1015957395).

## Revision 2 and retained first attempt

The first execution used source e741e0b029a50323aa78d5e6a19786abf2dfda67a98e86f2c13ec4022ddc4856 and reached result serialization after its fixed sampling. It exited 1 because a NumPy Boolean was not JSON serializable; it produced no results.json. The original source, protocol, complete stdout/stderr and failure delivery are retained. Revision 2 only converts contains_true_residual to a built-in bool before JSON serialization. Models, parameters, sample counts, seed, comparisons and decision rules are unchanged. This is a new scientific-source revision under a new task identity, not an infrastructure retry or an unrecorded rerun.

The normal Colab wrapper enforces CPU/wall limits and a 512 MiB address-space limit, which is distinct from RSS; actual RSS is reported separately.
