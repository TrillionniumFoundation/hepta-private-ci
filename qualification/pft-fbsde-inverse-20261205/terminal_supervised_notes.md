# From external terminal labels to a restricted boundary inverse

## Executed scope

This experiment tests the missing statistical step between supervised terminal outputs and first-passage inverse parameters. The main training labels come from a fixed external logistic teacher, independently of the first-passage model being fitted. A separate correctly specified experiment generates observations from sampled hitting times and random deadlines. Neither supervised learner is given the teacher's exact probabilities.

The final local run used 20 seeds and completed in **3.595 seconds** on 2026-12-05. The script has 371 lines, contains no `__future__` import, and requires NumPy and SciPy. It makes no network calls. **This new experiment has not been reproduced in the cloud.** Previous cloud results for other scripts do not establish cloud execution of this one.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python terminal_supervised_inverse.py --seeds 20 --output terminal_supervised_results.json
```

Source SHA-256: `bb4caff1acf96530add7d2eedd24082952e1740d537f7b5638e45f49077cf0eb`.

The JSON contains every seed, method, optimizer status, sample budget, confidence-set check, and numerical result. Standard deviations below describe variation across synthetic data seeds; they are not confidence intervals for real-world outcomes.

## Strong common prior and actual observations

All four logical clients use the same drift model

\[
\mu_\beta(u,v)=\phi(u,v)^T\beta,\qquad
\phi=(1,u,v,u^2,uv,v^2),
\]

with **known** variance \(s=0.45\), boundary distance \(d=0.8\), and discount \(\lambda=0.7\). The cell keeps those drift/diffusion parameters constant during each passage. Its terminal probability model is

\[
q_\beta(x)=\exp\left[-\frac{d}{s}
\left(\sqrt{\mu_\beta(x)^2+2\lambda s}-\mu_\beta(x)\right)\right].
\]

The inverse of an exact interior probability is

\[
a=-\log(q)/d,\qquad
\mu=\lambda/a-\frac{s}{2}a.
\]

This formula does not make a binary label into a probability. A single label 0 or 1 has no finite inverse drift under this model: the corresponding inverse limits are minus or plus infinity. Statistical estimation and prior information are required before the formula can be useful.

The clients observe different quadrants of \([-1,1]^2\), with 8, 12, 20, and 24 distinct contexts respectively. There are 64 total contexts. Their common feature basis and parameter conventions are explicit prior knowledge, not inferred from endpoint labels. Full-context experiments have rank 6.

## External teacher and supervised procedures

The main task uses

\[
p_*(u,v)=\operatorname{sigmoid}
\left(0.3+u-0.7v+1.2\sin(3u)\sin(2v)\right),
\qquad Y\mid x\sim\operatorname{Bernoulli}(p_*(x)).
\]

This teacher never calls the fitted first-passage formula. Its probabilities are generally incompatible with the common six-dimensional quadratic drift model. Therefore this task has no true six-dimensional passage-parameter vector to recover; only terminal prediction metrics are reported.

Each context has 1, 16, or 256 independent labels, requiring **64, 1,024, or 16,384 training labels per run**. Conditional Bernoulli counts are used without storing every individual bit. The five comparisons are:

1. **Frequency inverse:** estimate \(\hat q=(k+1/2)/(m+1)\), an explicit Jeffreys pseudocount; transform it to a drift target; fit the common linear drift coefficients.
2. **Plug-in precision-weighted inverse:** use the same target with delta-method weights proportional to \(m/[g'(\hat q)^2\hat q(1-\hat q)]\), where \(g(q)\) is the inverse drift. These weights depend on noisy responses and are not an exact finite-sample optimal estimator.
3. **Forward NLS:** fit raw frequencies in probability space, including exact 0/1 frequencies.
4. **Forward BCE:** fit the original Bernoulli likelihood using the counts. Both forward baselines independently start from zero coefficients and use analytic derivatives.
5. **Oracle-probability inverse:** replace estimated probabilities with exact teacher probabilities **only in a separately marked diagnostic branch**. Those probabilities are unavailable from inputs alone or one output label. This branch is not a supervised method and does not supply data to the other branches.

The inverse linear solve aggregates client \(\Phi^TW\Phi\) and \(\Phi^TWy\) statistics. It matches an independent stacked augmented-SVD solve, with maximum coefficient discrepancy **1.42×10⁻¹⁴** across all cases. These are logical clients in one process; the separate ring experiment supplies the actual multi-process protocol evidence.

All procedures use a coefficient penalty of \(10^{-8}\). The objectives have different units and geometry, so the same numerical ridge coefficient does **not** imply identical regularization effects or the same optimization objective. Numerical forward solvers are local procedures, not certified global optima.

## External-teacher results

The following values are mean probability MSE on 4,096 independently sampled test contexts. Exact teacher probabilities are used for evaluation only; an additional independent Bernoulli test set supplies sampled logloss in the JSON.

| Labels per context | Frequency inverse | Plug-in weighted inverse | Forward NLS | Forward BCE | Privileged oracle inverse |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.019275 | 0.082510 | 0.045828 | 0.025305 | 0.007757 |
| 16 | 0.017205 | 0.017558 | **0.007780** | 0.008056 | 0.007757 |
| 256 | 0.008049 | 0.008565 | **0.006391** | 0.006762 | 0.007757 |

At 256 labels per context, the corresponding standard deviations are 0.001187, 0.001701, 0.000556, 0.000977, and 0.001019. Expected logloss in excess of the true teacher's entropy is:

| Method, 256 labels/context | Excess expected logloss |
|---|---:|
| Frequency inverse | 0.023216 |
| Plug-in weighted inverse | 0.021818 |
| Forward NLS | 0.022022 |
| Forward BCE | **0.019035** |
| Privileged oracle inverse | 0.021892 |

Every NLS and BCE run reported optimizer success: **20/20 for each method in every one of the six task/budget groups**, or 120/120 calls per numerical baseline. That status does not prove global optimality or generalization.

With one label per context, all 64 raw frequencies are 0 or 1. The finite inverse estimate is entirely enabled by the stated pseudocount and shared function-class restriction. Small-sample NLS/BCE can overfit and produce poor logloss despite numerical convergence. The inverse's advantage on that particular small-data row is not evidence of a general training advantage; at larger budgets the forward methods outperform it on the external task. The plug-in precision weights are particularly unreliable with one label.

The oracle inverse is not a guaranteed lower bound on probability loss. It minimizes a transformed drift-space loss, and the external teacher is misspecified by the drift family. A forward probability/likelihood fit can therefore beat the oracle inverse in terminal prediction metrics, as it does here.

## Simultaneous uncertainty and model-family rejection

Each context uses an exact binomial Clopper–Pearson interval with per-tail error

\[
\frac{\alpha}{2K}=\frac{0.05}{128}=0.000390625,
\quad K=64.
\]

Bonferroni gives simultaneous coverage at least 95% for the 64 fixed-context probabilities **within one dataset**, conditional on the declared independent Bernoulli sampling model. This is not a simultaneous guarantee across all seeds, experiments, future queries, or adaptively selected validation procedures.

Since inverse drift is increasing in \(q\), each probability interval produces linear coefficient constraints

\[
g(q_i^{\rm lower})\leq\phi_i^T\beta
\leq g(q_i^{\rm upper}).
\]

An endpoint 0 or 1 gives an unbounded side instead of an invented finite value. The linear feasibility solver distinguishes feasible, mathematically infeasible, and unknown solver failure states.

| External task labels/context | Datasets whose simultaneous intervals covered all true probabilities | Datasets rejecting the quadratic drift family |
|---:|---:|---:|
| 1 | 20/20 | 0/20 |
| 16 | 20/20 | 0/20 |
| 256 | 19/20 | **20/20** |
| 4,096, separate interval-only check | 19/20 | **20/20** |

At 256 labels per context, nineteen runs have intervals covering every true external probability yet contain no coefficient vector in the chosen drift family. This identifies **representation mismatch**, not failure of the exact inverse algebra. Wide low-sample intervals conceal that mismatch. More observations can reveal that a target family is unattainable instead of making arbitrary endpoint targets solvable.

Real agent trajectories may be dependent or yield nonbinary quality scores. The binomial calibration used here would not automatically apply to those observations.

## Independently sampled correctly specified process

Only this separate task reports drift/parameter identification. It uses

\[
\beta_*=(0.8,0.15,-0.12,0.06,0.08,-0.04),
\]

whose drift is positive on the sampled domain. For each context and repeated observation:

- Sample a Brownian first-passage time directly from its inverse-Gaussian law, with mean \(d/\mu\) and shape \(d^2/s\).
- Independently sample a deadline \(D\sim\operatorname{Exp}(\lambda)\).
- Record the terminal label \(Y=\mathbf1\{\tau\leq D\}\).

The training-label generator does not evaluate analytic \(q\). Its probability is the discounted hitting transform because \(\Pr(D\geq\tau\mid\tau)=e^{-\lambda\tau}\). Analytic probabilities are used only for heldout evaluation and the separately marked oracle reference.

| Repeats/context | Total labels | Inverse probability MSE | BCE probability MSE | Inverse mean parameter relative error |
|---:|---:|---:|---:|---:|
| 16 | 1,024 | 0.002022 | 0.001319 | 0.465155 |
| 256 | 16,384 | 0.0001194 | 0.0001196 | 0.107685 |
| 2,048 | 131,072 | 0.00001659 | 0.00001587 | 0.040469 |

At 2,048 repeats, the inverse heldout drift RMSE is 0.013128 and BCE's is 0.012931. The inverse improves with additional independent observations, but does not remove the statistical sampling requirement. The privileged oracle inverse achieves probability MSE about \(3.09\times10^{-17}\); its small coefficient residual is affected by the declared ridge penalty. That number must not be attributed to learning from one input/output pair.

The correct model's interval system is feasible in all 20 seeds at every budget. True-parameter membership of the original inequalities is 20/20, 20/20, and 19/20 for the three budgets. An interval set may remain feasible even when the true vector falls outside it in a coverage-failure draw.

## Low-rank negative case

A separate observation design restricts every training context to one of the two coordinate axes. The \(uv\) feature is then zero, and the 6-column feature matrix has rank 5. Two different positive-drift fields, with interaction coefficient +0.35 or −0.35, generate **identical conditional terminal-label probabilities at all observed contexts**. Independently sampled labels cannot distinguish them regardless of the repetition count.

Their probability difference on unseen joint contexts has mean squared magnitude **0.004658** across seeds, while the maximum observed-context probability difference is exactly zero. This is a missing-excitation problem, not an optimizer that needs more iterations.

## What this closes and what remains open

The experiment supplies a concrete bridge from independently generated terminal labels to statistical probability estimates, transformed drift targets, and distributed linear sufficient statistics. It also supplies an uncertainty-aware rejection path when a proposed parameter family cannot express the target.

It does not recover arbitrary weights from initial input and final solution. It depends on repeated independent labels, a common known six-dimensional drift basis, fixed model geometry, and known diffusion/discount conventions. The external teacher results show representation mismatch and no general superiority over likelihood optimization. Natural-language outputs, actual Hepta checkpoints, externally measured agent-task gains, nonlinear circuit formation, cross-user adoption, WAN execution, privacy, and consensus remain outside this experiment.

