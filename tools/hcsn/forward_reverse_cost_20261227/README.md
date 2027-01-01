# Same-task forward and reverse differentiation costs

This experiment compares two analytical derivatives of the same frozen
`MovingImplicit` trajectory. It loads the exact inputs, external goals and
initial weights retained by the final 35-check qualification in
`forward_tangent_edit_20261227`; it does not construct a new task or teacher.
The objective is the unaveraged SSE over 64 steps and two outputs. The
two-dimensional inputs, initial state, fixed head, six shared affine control
parameters and four-dimensional retained-action nullspace are identical.

`PROTOCOL.json` was written and independently inspected before the experiment.
`PRE_REGISTRATION.json` records its byte identity and the absence of a result
directory at that time. The protocol fixes one warmup and five measured
gradient evaluations per route, alternating their order, followed by exactly
three attempted projected-gradient updates per route. No settings are chosen
from the measured timings or losses.

## Observed result: agreement without a demonstrated speed advantage

The first and only planned execution passed all 20 checks. All 13 bound
source/evidence hashes still match. The maximum scaled gradient difference
at the fixed initial parameters is 1.2871734531194764e-15. Across the three
updates the scaled weight difference is 4.163336342344337e-16 and the maximum
scaled difference across all candidate losses is 5.7968688916022815e-15.
The candidate acceptance sequences and step sizes agree, and both retained
trajectories have zero observed drift. This is numerical agreement within
the declared tolerance, not bitwise equality.

The five measured samples per route, excluding the separately counted
warmup, give the following wall times:

| Scope | Forward median [min, max], ms | Reverse median [min, max], ms |
| --- | ---: | ---: |
| Complete actual forward plus gradient | 50.269 [48.706, 59.645] | 45.555 [43.167, 54.837] |
| Actual forward component | 42.971 [40.985, 50.418] | 41.235 [38.961, 51.098] |
| Derivative component | 8.216 [7.272, 9.590] | 4.145 [3.103, 5.813] |

The forward/reverse ratio of complete-gradient medians is 1.10349; the
derivative-component ratio is 1.98225. These observations favor the cached
reverse implementation for the repeated initial-gradient computation. They
do not support a forward differentiation speed advantage for this profile.

The separate, single three-update optimization run took 1.31202 seconds for
forward and 1.40556 seconds for reverse, including candidates and retained
replays. Its timing order differs from the repeated initial-gradient timing.
Both numbers are retained: candidate work dominates this tiny experiment,
the host is shared, and one optimizer run per route cannot support a training
speed claim. No extra runs were selected to resolve the difference.

| Accepted update | Common step size | Candidates attempted by each route | SSE after update, rounded |
| --- | ---: | ---: | ---: |
| Initial state | — | — | 4.115007701 |
| 1 | 1/64 | 7 | 3.269209005 |
| 2 | 1/128 | 8 | 2.736798763 |
| 3 | 1/128 | 8 | 2.383241620 |

All work below includes warmups, the five samples and the optimization:

| Measured work | Forward | Reverse |
| --- | ---: | ---: |
| Actual rollouts | 35 | 35 |
| Completed implicit steps | 2,144 | 2,144 |
| Successful-step root-equation evaluations | 22,381 | 22,327 |
| Actual channel evaluations | 29,389 | 28,759 |
| Extra analytical local Jacobians | 576 | 0 |
| Propagated tangent column-steps | 3,456 | 0 |
| Original discrete cell pullbacks | 0 | 576 |
| Candidate replays | 23 | 23 |
| Retained replays | 2 | 2 |

The root counts differ by 54 even though the trajectories agree at floating
precision; the record preserves this difference. Training alone uses 1,760
steps per route and 17,911 versus 17,857 root-equation evaluations. Four shared
boundary-cost inversions require 48 cost-excess evaluations; the shared Q
construction uses one SVD. No step failed, so no internal failed-step root
work is unaccounted for. `results/local/QUALIFICATION.json` retains every role,
sample, gradient, direction and candidate, and `TRAJECTORIES.npz` retains the
arrays. `results/EXECUTION.json`, `STDOUT.log` and `STDERR.log` preserve the
single execution record.

The environment was Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0 on local
Linux x86-64, with nine visible CPUs and OpenBLAS reporting nine threads.
The timer was `CLOCK_MONOTONIC`; neither core placement nor frequency was
controlled.

The audit's separate
[fixed-target diagnostic](../../../research/hcsn_audit_20261227/FIXED_TARGET_DIAGNOSTICS.json)
finds all 64 original margin/Risk targets outside the current boundary-box
geometric image. The frozen objectives are unchanged here. Their residual
cannot be interpreted as complete target realization, and this derivative
comparison supplies no task-quality or generalization result.

## The two derivatives

Let \(s_t=F(s_{t-1},r_t)\), \(r_t=[z_t^T,1]\Theta\), and
\(\hat y_t=W^T p(s_t)+a\), with the pair observation
\(p=(x-b,P)\). Writing \(A_t=F_s\), \(B_t=F_r\),
\(H_t=p_s\) and \(D_t=[z_t^T,1]\otimes I_2\), the forward route uses

\[
S_t=A_tS_{t-1}+B_tD_t,\qquad S_0=0,\qquad
\nabla_\theta L=\sum_t (W^TH_tS_t)^T\,2(\hat y_t-y_t).
\]

It propagates all six columns and calls the frozen `local_jacobians` directly.
A guard forbids cell pullbacks in this route. The reverse route calls the
original discrete `MovingImplicit.pullback` on the actual returned Step
objects. At each time it adds the local SSE observation cotangent to the
future-state cotangent, then carries the returned old-state cotangent to the
previous step. Its output seed follows the frozen observation ordering:
`[Call, Risk, margin, boundary]`, with zeros in the Call and boundary slots.
The returned physical target-boundary cotangent is multiplied by the exact
raw-logit sigmoid derivative before accumulating the outer product with the
shared feature row. A guard forbids forward local-Jacobian calls in this route.

Both methods independently perform a complete actual forward rollout and
retain the same full Step tape for this experiment. The reference Step already
caches root and observation partials needed by reverse mode. The existing
forward local-Jacobian routine evaluates the channel fields again. Actual
channel calls are counted, so this implementation difference is visible.
The test does not measure an optimized streaming forward implementation or
establish a memory advantage.

## Identical optimization and retention

Both routes use \(d=-Q(Q^T\nabla L)\), start each line search at
\(\alpha=1\), permit at most 16 halvings, and apply the same Armijo constant
\(10^{-4}\) and resolved-decrease floor. Every candidate is independently run
from the original initial state. A rejection leaves the old weights unchanged.
This comparison contains no Gauss-Newton update, so different optimizer
convergence rates cannot be interpreted as differentiation speed.

The results retain every per-iteration gradient, direction, slope, trial
step size, trial loss and acceptance decision. Cross-route checks compare
these paths and the final full state/prediction trajectories, not just their
final losses. Each route also independently replays 16 zero-input steps before
and after training. The common nullspace preserves both intercept controls;
this retention claim is limited to the declared fixed inputs.

## Work and timing scopes

The ledger includes warmups, all measured gradients, all training baselines,
accepted and rejected candidates, final evaluations and both retained replays.
Boundary-cost initialization and the shared nullspace SVD are separately
counted. Independent wrappers count the actual step, reported root-equation,
channel, local-Jacobian and VJP calls. Failed internal root counts would be
reported as unknown; they are never reconstructed from successful-step data.

Gradient timings include the complete forward and derivative computation,
with each component also recorded. The five samples are reported individually
and by median and range. Optimization elapsed times include all candidate and
retained work; they are separate from the repeated initial-gradient timings.
The environment is an existing shared local CPU process, without controlled
core placement, clock frequency or thread settings. These are small-sample
observations of these specific implementations. They do not demonstrate a
large-model, multimodal, generalization or intrinsic algorithmic speed result.

## Reproduction

From the repository root, use a new output directory:

```sh
PYTHONDONTWRITEBYTECODE=1 python tools/hcsn/forward_reverse_cost_20261227/compare.py --out tools/hcsn/forward_reverse_cost_20261227/results/reproduction
```

The runner rejects changed parent evidence or source hashes. It requires only
the existing NumPy/SciPy environment and the frozen local dependencies. No
network access, dataset download or cloud session is used.
