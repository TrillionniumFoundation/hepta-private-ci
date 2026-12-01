# Independent numerical tests of the proposed neuron

## Financial operator

`check_finance_pdes.py` treats the equity boundary as unknown. For every
candidate boundary it solves the debt maturity PDE by a Rannacher start and a
Crank–Nicolson scheme, followed by a centered finite-difference equity ODE. Each
right-hand side is affine in the unknown boundary. A one-sided fourth-order slope
at zero determines the boundary; a decaying homogeneous condition closes the
far field. Independently, time-domain integration of the hitting density checks
both the physical and the discounted first-passage transforms. The ODE/PDE
solver uses neither the closed-form debt price nor the analytical boundary.

Six cases cover the original Table I example, zero liquidity premium, one quarter
and four years of maturity, negative log drift with reduced recovery, and zero
recovery. Four grid resolutions per case are retained in
`finance_pde_results.json`. At 1,920 spatial intervals, across the six cases, the
largest absolute errors were 0.000773 in boundary, 0.002034 in equity and 0.000862
in bond value on the tested log margins. Across 180 selected comparisons, the
largest absolute discrepancy between the discounted/ordinary hitting mass and
its direct density integration was 3.34e-16 (rounded up).

Run `PYTHONPATH=../theory OPENBLAS_NUM_THREADS=1 python check_finance_pdes.py`
from this directory, with the companion `he_xiong_reference.py` on the given
Python path. The original model is He & Xiong, 2012, *Journal of Finance*,
67(2), 391–430, equations (5)–(12), DOI 10.1111/j.1540-6261.2012.01721.x.

## Supervised event-time prediction

`SURVIVAL_PROTOCOL.md` specifies the two generative mechanisms, censored
likelihood, disjoint subject holdout, and time-bin tuning. Running
`OPENBLAS_NUM_THREADS=1 python learn_first_passage.py` recreates the data from
the declared seeds and writes all fits, including failures, to
`first_passage_learning_results.json`. Four models require 72 individual fits
across both mechanisms and four independent seeds. All 72 converged.

| Generating mechanism | Fitted model | Held-out censored NLL | Mean Brier, six horizons |
|---|---|---:|---:|
| Brownian first passage | First passage | 0.64117 | 0.18078 |
| Brownian first passage | Weibull | 0.71183 | 0.18204 |
| Brownian first passage | Time-varying piecewise hazard | 0.70634 | 0.18020 |
| Brownian first passage | Constant hazard | 0.80607 | 0.20395 |
| Weibull proportional hazard | First passage | 0.52497 | 0.10110 |
| Weibull proportional hazard | Weibull | 0.40947 | 0.09888 |
| Weibull proportional hazard | Time-varying piecewise hazard | 0.45773 | 0.09905 |
| Weibull proportional hazard | Constant hazard | 0.85582 | 0.13119 |

The correctly specified model had the best event-time NLL in every seed under
both mechanisms. Under Brownian data, the piecewise model slightly improved
the six-horizon mean Brier score, which uses only survival probabilities at the
assessment times. The aggregated scores have different meanings. These experiments
isolate the within-neuron time distribution using synthetic first-event labels;
they do not estimate an advantage for a multimodal encoder.

## Direct estimation with censored data

`gpu/PROTOCOL.md` derives a restricted no-BP update for two weight maps using
an exponential censor clock, replicated observations at each labeled context and
known diffusion scale. It preregisters a margin of 0.001 nats/trial against pooled
Wald maximum likelihood and uses withheld stimulus contexts.

## Two binary observation windows

For a unit-diffusion log distance u>0 and speed v>0 toward the barrier, a
memoryless observation clock with rate L records the event with probability
p=exp(u*(v-sqrt(v^2+2L))). Set a=-log(p); squaring the equation gives

    L/a = v/u + a/(2*u^2).

Two distinct positive clock rates identify normalized distance and drift through
a two-point slope and intercept. A single probability admits a continuum of
parameter pairs. With each observation independently sampled at one of the two
rates, the determinant of the per-pair Fisher matrix for log u, log v is

    product_i[p_i/(1-p_i)] * (v*a_1*a_2*(1/s_1 - 1/s_2))^2,

where s_i=sqrt(v^2+2L_i). It collapses for equal rates and quantifies the
loss from poorly separated or saturated probes. This inversion uses binary
event-before-expiry measurements; it requires neither individual event times nor
the analog voltage. The probabilities are population quantities.

`dual_expiry.py` simulates a paired design on 5,000 parameter settings.
At 1,024 independent observations per rate, recovery of both parameters within
25% occurred at 7.18% of settings with rates (0.05,0.1), 71.04% with rates
(0.2,2), and 82.74% with rates (0.1,8). The denominator includes parameter
settings whose noisy estimates fall outside the positive parameter domain.
`dual_expiry_results.json` also records inadmissible cases and lower and higher
observation budgets. Separate population quadrature in
`gpu/censor_sensitivity.py` measures the effect of misspecifying the censoring
law of the continuous-time direct estimator. For u=0.8, v=0.6 and mean censor
time 1/0.6, a shape-two Erlang censor gives +47.64% asymptotic speed bias, and
a uniform censor gives +43.77%. The exponential control recovers both inputs
to 1e-11 numerical tolerance.

## Fixed-budget event-time learning

On independent held-out keys, the pooled censored likelihood estimated with
analytical scores was checked separately from PyTorch reverse mode. Four new
cohorts in `gpu/fixed_budget_protocol.md` were generated after locking a
fixed total of 65,536 terminal outcomes per allocation. In each cohort, all
allocations were compared on identical held-out examples. The number of cohorts
within 0.001 nats/trial of the pooled estimate is shown below.

| Trials per training key | Distinct training keys | Direct moment write | Direct write plus one Fisher scoring step |
|---:|---:|---:|---:|
| 16 | 4,096 | 0/4 | 0/4 |
| 64 | 1,024 | 1/4 | 4/4 |
| 256 | 256 | 4/4 | 4/4 |
| 1,024 | 64 | 4/4 | 4/4 |

The Fisher update uses the analytic first derivatives of the observed arrival-time
distribution and a 16-dimensional linear solve. It did not backpropagate through
an upstream encoder. With 16 observations per key the empirical moment fit lacked
three or more observed events at 80 of 16,384 keys across the four cohorts, and
floored 892 noisy speed estimates. At 256 observations there were enough observed
events at all keys and just three floored estimates. This finite-sample effect
persists at equal total label cost.
