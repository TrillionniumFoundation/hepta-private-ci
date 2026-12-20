# Finite joint-utility policy learning

Subsequent independent verification is recorded in [LEARNING_REVIEW_ZH.md](LEARNING_REVIEW_ZH.md) and `LEARNING_REPLAY.json`. It retains the raw six negative context differences, identifies one as a rounding-scale tie (five are below `-1e-12`), and clarifies that `myopic_then_emit` repeats one-step lookahead. The learned policies use more expected modeled work than that baseline; the original comparison establishes higher priced net utility under the same cap, not matched-work efficiency. Original protocol, parameters and result records are unchanged.

Synthetic research model; no media generation or foundation-model training is measured.

Status: **complete**. Earlier retained attempts: 0.

Protocol SHA-256: `b075fdb1665eee13a83247c47be94454fbe7a19a74bed67cbaff62cdd340bd2e`. Source SHA-256: `0ba27b6dcb1fe5bb9567c36ce8f5c62bd3567084d331b0ae58490391ad45a940`.

The fixed model has four quality bits, four refinement actions, an emit action, four continuation steps and five modeled work units including emission. Terminal utility is 0.08 per good bit, 0.16 per text/audio or image/video pair, and 0.36 when all four are good. Contexts specify success, interference and one-time refinement prices. Quality bits are not modality-presence masks.

A 581-parameter tanh MLP is trained by full-batch Adam ascent on the exact expected terminal utility minus registered action costs. Exact policy-evaluation DP and occupancy adjoints provide the gradient. The environment and utility stay fixed; no Bellman action labels, learned reward, or held-out outcomes train the policy. The final fixed-iteration checkpoint is used for every seed.

## Held-out contexts

| Policy | Net utility | Terminal utility | Cost | Modeled work | Oracle gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| exact_bellman | 0.274050 | 0.491808 | 0.217758 | 4.8036 | 0.000000 |
| myopic_then_emit | 0.192998 | 0.362892 | 0.169894 | 4.1393 | 0.081052 |
| uniform_including_emit | -0.007280 | 0.144315 | 0.151595 | 3.3616 | 0.281330 |
| fixed_round_robin | 0.220880 | 0.463772 | 0.242892 | 5.0000 | 0.053170 |
| seed11_stochastic | 0.257221 | 0.493457 | 0.236237 | 5.0000 | 0.016830 |
| seed11_greedy | 0.257245 | 0.493423 | 0.236178 | 5.0000 | 0.016805 |
| seed29_stochastic | 0.261368 | 0.488909 | 0.227541 | 4.8886 | 0.012682 |
| seed29_greedy | 0.261236 | 0.488842 | 0.227606 | 4.8924 | 0.012814 |
| seed47_stochastic | 0.261523 | 0.485975 | 0.224451 | 4.8513 | 0.012527 |
| seed47_greedy | 0.261373 | 0.485337 | 0.223965 | 4.8452 | 0.012677 |

Across-seed mean greedy improvement over myopic: **0.066953**; paired context bootstrap 95% interval [0.0567448244438226, 0.07651216712502804]. Fraction of contexts where the across-seed greedy mean is worse: 0.0469. Every seed and context is retained. The interval conditions on the three fitted policies; it does not measure all training-seed uncertainty.

## Learning and derivative checks

| Seed | Initial train objective | Final train objective | Training wall seconds | Process CPU seconds |
| --- | ---: | ---: | ---: | ---: |
| 11 | -0.008285 | 0.240347 | 9.017 | 7.959 |
| 29 | -0.009938 | 0.245587 | 9.730 | 6.873 |
| 47 | -0.010494 | 0.245744 | 8.004 | 5.837 |

Central finite differences (first_seed_initial): passed=True, 32 checks, max absolute error=1.072e-12.

Central finite differences (first_seed_final): passed=True, 32 checks, max absolute error=5.321e-12.

## Accounting and interpretation

The exact trajectory-work distribution and the decomposition net = terminal utility - one-time costs are checked independently of the policy-gradient calculation. Modeled budget feasibility follows from at most four unit refinements plus one unit emission. It does not assert a physical CPU/GPU latency budget. All costs shown are research model quantities except explicitly measured wall/process CPU times.

Total measured wall seconds: 27.032; process CPU seconds: 20.894. Training, gradient verification and held-out evaluation are included in this total.

This experiment verifies utility-to-policy-parameter differentiation and measures learned-policy quality for a fixed finite expected-utility profile. It does not establish general recursive-NDU gradients, neural representation sufficiency, learned transition validity, four-modality media fidelity, or global optimality of MLP training. A residual oracle gap and unfavorable contexts are substantive outcomes, retained in LEARNING_RESULTS.json.
