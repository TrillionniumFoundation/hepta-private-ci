# Three-interval root-partition Torch engineering result

## Actual outcome and identity

One pinned CPU engineering job completed successfully on 2026-12-17 at
07:33:32 UTC (02:33:32 America/New_York). The root independently downloaded and
read the entire artifact at 07:45 UTC. No new training or scientific trial ran.

- Actions run: [49996098646](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49996098646).
- Job: 154111001140; attempt 1.
- Exact execution commit: 445a1e9ec3b604720c578a2addd5052326577167.
- Verifier source: b9c050ad0dfb519c1fe067dd853c6d86cb2aad35, frozen before execution.
- CPython 3.12.16, NumPy 2.4.6, Torch 2.14.1+cpu; one thread.
- Five engineering groups passed in 0.61424751 seconds.
- Training updates: 0; random draws: 0; GPU requested: false.
- Actual repository `just fmt --base b99de85284d9418af4c71a46c7bc0e14bdbfc6f1`
  and the following diff check both exited 0. The formatter's owner selection
  does not cover these experiment Python files; this is not a Ruff receipt.

The complete [artifact ZIP](results_20261217/raw_artifact.zip) is 77,713 bytes,
SHA-256 `be9146b67b00229f7b2f0e8e5cb36fc9cf6e354235d69050026b2421dadf58c0`.
Independent readback verified all 20 ZIP members, every one of the original
13 manifest pins, six source hashes in the result, the run/commit/attempt
identity, exact equality of result JSON and stdout, and empty stderr.
See [readback](results_20261217/artifact_verification.json),
[full result](results_20261217/result.json),
[execution identity](results_20261217/execution_identity.json),
[dependency versions](results_20261217/pip_freeze.txt), and
[complete decoded job log](results_20261217/job.log).

## What the executed checks establish

| Group | Observed result | Scope |
| --- | --- | --- |
| Density and sampling bridge | Broadcast physical gradient check passed; initial softplus gap 1.9287498479639178e-22 retained, pulled-back score 0.9999999999999999; fixed zero-count direct barrier partial 0; terminal gap 1e-20 retained | Same direct-gap CPU/F64 bridge and frozen inputs |
| Finite root partition | 12 configurations, four complete finite worlds per configuration; maximum value/gradient difference from Decimal-80 oracle 3.3306690738754696e-16 | Exact finite expectations, not sampled population evidence |
| Three-interval neural graph | All 23 parameter coordinates nonzero for eta 0, .7, 3; maximum gradient-recomposition error 4.163336342344337e-17 | Fixed input [-.4,.7], four supplied-base replicas, three resets and four heads |
| Reductions and payoff derivative | Noncontiguous two-branch reduction error at most 2.7755575615628914e-17; exp(-50) payoff derivative retained although the forward rounded to 1 | First-order analytic payoff cotangent |
| Rejection behavior | 15 invalid inputs and two higher-order derivative requests rejected | Declared API domain |

For the three eta settings, minimum absolute parameter gradients were
0.00015919079549550776, 0.00017652945519345794, and
0.0002536368838646764. Fixed count histories by step were
[[0,1,1,2],[0,0,1,0],[0,0,0,1]].

The independent recomposition combines separately evaluated physical-parameter
Jacobians, analytic conditional reset scores, and ordinary payoff derivatives.
It does not claim a wholly independent implementation of the complete Torch
graph. The reset kernel's separate 40-case Decimal verification remains a
different result.

The shared barrier was 0.9519946850308673. Later observed initial gaps had zero
parameter Jacobian at the fixed history, as required by the shared-barrier
update. Counting the same reset score four times changed the gradient norm by
0.6050817910323885, 0.6631196296029895, and 0.9131377805731133 respectively.
The positive changes explicitly demonstrate why four output heads do not
create four independent copies of one trajectory law factor.

## Consequence for the next implementation

This closes the execution gate for the frozen direct-gap three-interval,
first-order root-partition graph. It supports adding an explicitly priced,
budgeted categorical action and STOP layer as a separate candidate.

It does not execute or validate that newer candidate; it also does not establish
natural-media quality, IID expectation accuracy from these supplied bases,
population improvement, a sufficient encoder state, arbitrary-risk numerical
stability, GPU execution, native HIA support, or global deep-network optimality.
The original protocol and all outputs remain unchanged.
