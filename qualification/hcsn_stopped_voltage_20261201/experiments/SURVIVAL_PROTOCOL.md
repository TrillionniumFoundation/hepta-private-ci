# Learning a conditional time to first passage

Freeze this protocol before the first execution of the test split. This synthetic
experiment isolates the time distribution, separately from recognition, equity
pricing, recurrent reset, and text/vision pretraining.

- Four independently generated cohorts per condition, six fixed assessment
  horizons from 0.35 to 2.1. Each cohort has 80 training, 20 development and 60
  test subjects, 12 repeated trials per subject, with disjoint subject keys.
  Conditions reuse covariates, censor times, and subject partitions, with a
  separate event draw per generating law.
- A unit-diffusion Brownian distance with constant negative drift induces an
  inverse Gaussian time. Log-distance and log-speed depend on observed trial and
  subject covariates. A second mechanism is a Weibull proportional hazard. Both
  data-generating parameter maps are log-linear in the same input basis. A
  lower-dimensional predictor and a richer smooth approximation are eligible.
  Exogenous censoring is uniform on [0.4, 3.0], independent of covariates and
  event time.
- Fit both correctly specified rival mechanisms to each condition. Add a piecewise
  exponential hazard with time-varying covariate effects. Its integrated hazard
  is continuous. The nonparametric approximation uses equally spaced knots
  between 0 and 3, with the last intensity extending beyond the last knot.
  Choose bin count in {4, 8, 12} and ridge in {0.5, 3} using only development NLL.
  A covariate-free exponential model gives an intercept-only reference.
- Draw first passage times with NumPy's Wald sampler. No Brownian time-grid
  approximation enters the labels. Fix diffusion to one, since crossing times
  only identify distance and drift relative to volatility. Optimize the exact
  censored likelihood. Report held-out censored log loss per trial and Brier
  score averaged over the specified horizons. Oracle uncensored test times enter
  Brier scoring only. Log likelihood omits the independent censor density, a term
  shared by all models.
- Record all fitting time including development tuning, separate from data
  simulation/evaluation. Report independent training-cohort variability, model
  failures, number of fits and held-out results for all four models. Clock
  comparisons are limited to this scalar duration regression.
