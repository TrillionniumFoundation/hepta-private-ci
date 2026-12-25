# Action-constrained weight editing on the frozen Hepta E6 development set

The six predeclared fits and all twelve evaluation arms completed. Direct convex solves were faster and reached lower surrogate loss; they did not improve the full control objective. The full-feature teacher-support Adam arm passed the four comparisons against E6 under both stored transition laws. Its mean payoff remained below the actual zero159 parent. No candidate was deployed.

## Reproduction inputs

The experiment uses the existing risk159 scientific package, whose protocol SHA256 is `d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe`. Authorized private world, feature and checkpoint material must be supplied separately. Public files contain source, fixed protocol identities and aggregate results. They do not contain the 80,425 rows, candidate parameters, raw PMFs or model weights.

```sh
python3 build_constraints.py --reference private-inputs/risk159 --output private-inputs/constraints
python3 build_cloud.py --help
python3 evaluate_actions.py --reference private-inputs/risk159 --fit private-inputs/ACTION_FIT.zip --output evaluation
python3 -m unittest discover -v -p 'test_*.py'
```

`build_cloud.py` combines the unchanged solver, runner and frozen protocol into the submitted source. It requires explicit output, constraint, remote-input and task identifiers. The generated runner expects its verified NPZ at `../inputs/CONSTRAINTS.private.npz` relative to its working directory. The same generated source ran locally after the HeptaRuntime Colab endpoint disappeared; `LOCAL_EXECUTION_INTENT.json` records this fallback. This result is not a successful Colab execution.

The constraint builder validates the original source, world and preparation identities. The evaluator validates all six parameter identities and exact norm bounds, uses the original single-state binary64 action forward, freezes all actions, then evaluates both transition laws. The independent law is another existing simulation law, not fresh market observations. All 177 worlds were previously exposed.

## Matched fitting comparison

All methods start at zero and use the same Frobenius radius, approximately 0.6290078694. Every world has total objective weight 1/177. Root fitting uses 572 constraints; teacher-support fitting uses 2,765 constraints over 1,052 states. Removing the extra features zeros four columns in each continuation block while preserving the same analytic terminal decoder.

| Scope | Direct loss | Adam loss | Direct CPU seconds | Adam CPU seconds |
|---|---:|---:|---:|---:|
| Root | 0.000464751637 | 0.000583192300 | 0.020008 | 0.299562 |
| Teacher support | 0.000639833076 | 0.001003047602 | 0.020012 | 1.091592 |
| Teacher support, extra features removed | 0.000737156127 | 0.001098996955 | 0.023139 | 1.178886 |

Direct fitting used 0.063159 CPU seconds; Adam used 2.570040. The ratio 40.69 applies only to these small fits. Preparation, verification and trajectory evaluation are separate costs. All three direct numerical dual gaps satisfied the declared stopping rule, and all projected-gradient fallback counts were zero. The direct algorithm still uses explicit derivatives of its surrogate; both methods make zero model-backpropagation calls. Adam takes 4,096 explicit affine-objective steps per arm. This is not a comparison against full-model end-to-end training.

## Full learned-law policy outcomes

Payoff is the finite simulated utility return. CVaR is computed from the pooled equal-world loss distribution, not by averaging per-world CVaRs. NDU is mean minus one quarter of CVaR95 minus one hundredth of expected calls.

| Policy | Mean payoff | CVaR95 loss | Calls | NDU |
|---|---:|---:|---:|---:|
| E6 | 0.2041383001 | 1.2177112185 | 4.4358739611 | -0.1446482441 |
| Analytic terminal, zero159 parent | 0.2173274361 | 1.2013929745 | 4.5804070481 | -0.1288248780 |
| Exact teacher | 0.3111795985 | 1.1856809172 | 4.2455211044 | -0.0276958419 |
| Root direct | 0.1384743708 | 1.2128089621 | 3.0161489105 | -0.1948893589 |
| Root Adam | 0.1554602065 | 1.2077387983 | 3.0436534340 | -0.1769110274 |
| Teacher-support direct | 0.1832110349 | 1.2144517665 | 3.6252949047 | -0.1566548558 |
| Teacher-support Adam | 0.2108750413 | 1.1916203640 | 3.8177006655 | -0.1252070563 |
| No-extra-feature direct | 0.1801016659 | 1.2036666554 | 3.6915134058 | -0.1577301320 |
| No-extra-feature Adam | 0.1961863255 | 1.1939589160 | 3.7318829646 | -0.1396222332 |
| Reversed support-direct edit | 0.1855427514 | 1.2197057638 | 4.6530530879 | -0.1659142204 |
| Prior MSE direct | 0.1851296640 | 1.2250017077 | 5.1367327208 | -0.1724880902 |
| Prior MSE Adam | 0.1890487655 | 1.2206623716 | 4.6313785521 | -0.1624306129 |

`RESULT.public.json` retains both laws, all metric identities, all failures, action agreement counts and the full compute ledger. Evaluation used 804,250 cached-feature residual forwards and 37.252546 CPU seconds. It did not rerun the encoder or train on fresh worlds.

## What this resolves

The independent `dual_review` package proves a joint necessary norm of at least 9.908282114 for the weak teacher-action closure, compared with the allowed radius of 0.6290078694. The strong-margin lower bound is 10.234672802. These exact real-affine bounds explain why locally feasible actions cannot all be installed in shared weights. They do not exclude useful partial repairs. The F64 extension remains conditional on the stated backend arithmetic profile.

The empirical result separately establishes objective misalignment: even a numerically optimal action-margin fit can have worse NDU than an unfinished gradient fit. A subsequent experiment therefore enumerates the full NDU along fixed direct-edit directions. That is a new, separately frozen experiment; its results must not be retroactively mixed into this six-arm protocol.

The true transaction parent includes decoder identity. Restoring zero residual weights recovers `analytic_terminal_only + zero159`. Restoring original E6 requires restoring its decoder configuration as well. Passing comparisons against E6 alone is insufficient to claim that an edit preserves its actual parent.
