# Observed-action decision credit: research candidate

This additive module addresses a specific diagnostic failure: improved prediction MSE need not improve selected actions. It optimizes expected task reward directly from logged chosen actions and known logging propensities. It is a standard inverse propensity score (IPS) actor with L2 regularization, not a new learning algorithm, doubly robust estimator, production seven-cell integration, or evidence of recursive self-improvement. The existing MSE implementation is untouched.

## Interface and data contract

`LoggedBandit(x, actions, rewards, behavior, support, row_ids, reward_bounds=(0.,1.), propensity_floor=.05)` stores a finite `N×D` feature matrix, one integer action and one bounded scalar observed reward per row, and a complete `N×K` logging distribution. `support` is a Boolean matrix that must equal `behavior > 0`; it does not say whether each action happened to be sampled. Each row has a unique nonempty string ID. Intercepts are explicit feature columns.

`FrozenActor(weights, training_ids=())` stores a `D×K` linear softmax policy. Arrays are copied into immutable bytes-backed storage. `fit_ips(batch, parent, steps=200, learning_rate=.05, l2=.001)` returns a new actor, preserving the parent and recording the union of training row IDs.

The optimizer sees only the reward for the action actually taken. A reward matrix, fabricated unchosen labels, NaN values, malformed probability vectors, negative probabilities, probabilities below the declared floor, invalid bounds, and inconsistent support are rejected. The current unmasked softmax policy family requires full logging support for every action. Partial support causes training rejection and an evaluation `NoUpdate` result; a future masked policy would require a separate contract.

## Objective and derivative

For logged rows `(x_i, a_i, r_i, b_i)` and policy `pi_W`, the objective is

`J(W) = mean_i[r_i * pi_W(a_i|x_i) / b_i(a_i|x_i)] - (lambda/2) * ||W||_F^2`.

Its derivative is

`grad J = mean_i[x_i outer ((r_i*pi_W(a_i|x_i)/b_i(a_i|x_i)) * (onehot(a_i)-pi_W(.|x_i)))] - lambda*W`.

This is plain gradient ascent on an empirical IPS objective. There is no claim of convexity, convergence to a global optimum, or improvement from training loss alone. The held-out decision is separate from training.

## Frozen paired evaluation

`evaluate_pair(batch, candidate, baseline, *, alpha=.05, minimum_gain=0., assumption='descriptive', comparisons=1, fixed_cost_delta=0.)` compares two frozen policies on evaluation rows disjoint from their recorded training IDs. The paired observation is

`d_i = r_i * (pi_candidate(a_i|x_i) - pi_baseline(a_i|x_i)) / b_i(a_i|x_i)`.

The reported gain is `mean(d_i) - fixed_cost_delta`. This cost is a previously fixed, known candidate-minus-baseline per-decision cost expressed in reward units. Action-dependent observed cost must already be included in bounded reward. A noisy cost estimate requires its own uncertainty treatment and must not be passed off as a known constant.

Default `assumption='descriptive'` reports the paired mean but always returns `NoUpdate`, without a confidence bound. This is the appropriate mode for deterministic replay or enumerated examples.

Under the explicit `iid_frozen` assumption, let `R=max(abs(reward_bounds))`, globally valid `p_min=propensity_floor`, and `B=R/p_min`. Since `d_i` lies in `[-B,B]`, the one-sided fixed-sample Hoeffding lower bound for `M=comparisons` pre-frozen comparisons is

`LCB = mean(d_i) - fixed_cost_delta - B*sqrt(2*log(M/alpha)/N)`.

`Candidate` is returned only when `LCB > minimum_gain`; otherwise the result is `NoUpdate`. `production_adoption` is always false. The result is a research review signal and does not deploy or change an owner state.

The confidence statement requires correct logging probabilities, iid evaluation rows independent of candidate construction, a fixed sample count, globally valid reward/support/floor declarations, and policies, hyperparameters, threshold, cost, and comparison count frozen before viewing evaluation outcomes. Disjoint IDs do not establish those assumptions. The maximum ratio observed in this sample is not a justified global variance bound. The union bound covers the declared finite set of pre-frozen comparisons; it does not authorize adaptive repeated reuse of an evaluation set. The module verifies row-level consistency and detects recorded training overlap, but it cannot authenticate data provenance or certify independence.

## Validation completed

Seven unit tests passed with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B -m unittest test_decision_credit -v` (0.114 seconds reported by unittest). Module plus tests total 311 lines. Tests cover:

1. Analytic IPS/L2 derivative against central finite differences on nontrivial contextual features.
2. Exact logging-propensity expectation for an enumerated two-action example, treated as descriptive rather than iid evidence.
3. Fixed-sample Hoeffding arithmetic, finite-comparison correction, known cost subtraction, and rejection when evidence is insufficient.
4. Independently generated logged actions with previously frozen policies: a positive lower bound permits research review, while an added fixed cost blocks it.
5. Immutable parent weights, a genuinely changed candidate, and rejection of recorded train/evaluation overlap.
6. Missing behavior support, including the conservative no-change response for the unmasked policy family.
7. NaN, negative/out-of-range probabilities, out-of-bounds rewards, unchosen-reward matrices, invalid action dtype, negative regularization, and feature-width mismatch.

These are mathematical and interface tests, not the independent multi-regime diagnostic or real-task competence evidence. The root task is responsible for the frozen cloud diagnostic and for any eventual repository integration decision.

## Primary references

- Swaminathan, A. and Joachims, T. (2015). *Counterfactual Risk Minimization: Learning from Logged Bandit Feedback*. ICML, PMLR 37:814–823. https://proceedings.mlr.press/v37/swaminathan15.html ; https://arxiv.org/abs/1502.02362 . The module uses the logged-bandit IPS principle; it does not implement this paper's variance-regularized POEM method.
- Hoeffding, W. (1963). *Probability Inequalities for Sums of Bounded Random Variables*. JASA 58(301):13–30. https://doi.org/10.1080/01621459.1963.10500830 . The implemented confidence radius is the elementary bounded-independent-variable inequality.
