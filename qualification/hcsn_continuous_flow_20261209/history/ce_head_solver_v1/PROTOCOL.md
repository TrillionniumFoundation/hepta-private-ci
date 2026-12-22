# HCSN frozen-head explicit CE derivative study — protocol v1

2026-12-09 (user date). Authored after the historical head-phase results were read,
before this study decodes actual fit records or runs any actual fit. Existing
public test results are historically observed; no new-blind-test claim is made.

## Question and fixed objective

Compare explicit-derivative Newton-CG, actual-autograd-gradient Newton-CG with the
same analytic HVP and line search, and actual-autograd LBFGS. All three start from
the same transformed parent and optimize the same full ten-class cross entropy:

`mean(CE(X theta, y)) + lambda * sum(theta[:-1]**2)/2`.

Original H48 and H48+Q48 feature structures, coordinates, masks and parent are
unchanged. Lambda sequence is `[1e-6,1e-4,1e-2]`. The intercept is unpenalized.
This is the original standardized absolute regularizer, not a new physical or
anchored regularizer. Introducing that objective is a separate study.

Train source contains 7494 rows. Fit is exactly zero-based `i % 5 != 0`, 5995 rows.
The other 1499 records are not decoded or scored here. Full-file SHA verification
does read their raw bytes. No public-test file is opened. Input bytes and SHA256
for model, features, labels, and the two original coordinate files are constants
in the runner. Coordinates must also recompute bit-exactly from fit rows. Parent
physical F32 round-trip must be bit-exact.

## Solvers and common terminal gate

Every fit has a 240-second optimization wall limit, checked at calls/closures.
Mandatory terminal objective/gradient diagnostics are separately timed and may
complete after this optimization budget; no further optimization step is then
allowed. All methods are CPU F64, single Torch/BLAS thread on the same ROG Linux
machine. Colab is used first for independent toy/autograd qualification because
the enabled Colab command tool cannot upload the larger private feature file.

Newton-CG has at most 100 outer steps, 1500 CG steps per solve, diagonal
preconditioning, CG relative tolerance `min(0.1,sqrt(||g||))` with absolute floor
1e-13, fixed damping ladder `[0,1e-10,1e-8,1e-6,1e-4,1e-2,1]`, and at most 40
Armijo halvings with c=1e-4. The objective is never modified by solver damping.
CG operates in zero-common-intercept directions, preserving the initial common
bias; nonbias common directions remain in the actual original objective.
Every actual inner residual is recomputed. A truncated but descending CG direction
may be line-searched, with its incomplete inner status retained.

The autograd Newton arm obtains CE objective, probabilities, and its true
`.backward()` gradient in one Torch forward. Those probabilities are reused by
the same HVP; no duplicate analytic gradient is charged every iteration.
NumPy objective evaluation handles the common line search. Final explicit
gradient independently checks every solver.

LBFGS uses lr=1, max_iter=4000, max_eval=8000, history_size=100,
tolerance_grad=1e-9, tolerance_change=0, strong_wolfe. Each closure performs real
backward and is counted. The larger budget corrects the old nonconverged baseline;
it does not guarantee this solver converges.

All three pass only when the final independently computed maximum absolute CE
gradient is <=1e-8. Objective and physical F32 differences are retained. A finite
unconverged candidate is saved for diagnosis and cannot establish a matched
quality speed advantage. If one method fails, retain it; do not change lambda,
targets, gate or start after observing fit outcomes. Any operational correction
uses a new attempt identity and records predecessor cost.

## Execution units and outputs

There are 18 fixed fits: two structures times three lambdas times three methods.
The runner accepts `--data-dir`, new `--out`, and optional family/method/lambda
selectors. Selection only partitions this fixed grid into bounded jobs; it does
not change its scientific schedule. To fit inside a 600-second tool entry,
run at most two worst-case 240-second fits per request, preferably one fit or one
lambda/method partition. Every fit gets its own durable start/result and Newton
progress records. Files and source/input identities are sealed before later
quality work. Old evidence is read-only and new output paths must not exist.

This entry performs no calibration, validation selection, new encoder inference,
test scoring, or deployment. It writes actual F64 coefficients and materialized
F32 HCPHEAD1 heads. Expanded head evaluation must use the original production H48
readout followed by the separate Q48 FMA sum; a single rearranged 96-vector dot
is not a substitute. The baseline parent state prefix must remain unchanged.

## Qualification and subsequent quality evaluation

Before real fits: run fixed synthetic objective/gradient/HVP finite differences,
symmetry, an intercept-only global optimum with empirical class frequencies, an
independently implemented SciPy finite-difference BFGS objective, and mandatory
Torch autograd gradient/HVP comparison. These do not read real model/data.
Cloud qualification must invoke `qualify_ce_newton.py --require-torch`.

After all 18 fits have terminal records and the convergence outcomes are sealed,
the parent researcher may run the separately declared native quality phase using
the original evaluator, split, fixed 64-update fit-only scalar calibration and
original validation ordering. All candidates/selected heads must be frozen
before one planned public-test regression replay. This needs a separate concrete
quality protocol; this solver runner grants no adaptive use of validation/test.

Report preparation, each solver, line searches, autograd counts, HVPs, terminal
diagnostics, materialization, runtime setup and all failed attempts. Cold-start
and method-internal costs are different scopes. One small frozen-head CPU study
does not prove whole-network, multimodal, or pretraining acceleration.
