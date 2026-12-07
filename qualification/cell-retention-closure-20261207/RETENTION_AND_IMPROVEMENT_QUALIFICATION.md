# Retention, useful differentiation and finite improvement qualification

Date: 2026-12-07. Work branch: `work/cell-retention-closure-20261207-audit`.
Implementation through `9d070a8c`; original numerical study at `b1a1cf41`,
function-space repair at `82dc0a8c`, observed-subspace study at `263d39fe`,
finite outer study at `a97be9f5`.

## Scope and concrete result

The implemented research slice includes actual trainable heads, preservation of
old functions, bounded shared/private proposals, strong function-matched linear
controls, source-separated selection, complete checkpoints, and actual SQLite
CellOwner replay plus new inference after an independent process restart. It also
includes two generations of a finite improvement program learned from numerical
task outcomes. The ordinary finite-search control reaches the identical program.

The strongest supported conclusions are:

1. Private function-space updates remove a real factor-optimization pathology.
2. An observed shared subspace helps new tasks with few samples when that prior
   is relevant. Adaptive shared/private selection avoids some negative transfer.
3. A learned finite allocation rule removes unnecessary fitting/validation work
   on the measured new task families. Its outer search has not yet amortized.
4. Conventional baselines can implement these same successful mechanisms.

These experiments do not establish semantic generality, unique biological
advantages, production daemon adoption, or general recursive self-improvement.
The existing foundation encoder remains frozen in the software interface. All
completed efficacy runs described below use declared synthetic numerical data.

## Original cloud evidence and negative result

The original retention development execution ran through HeptaRuntime on Kaggle
CPU, provider request `hc-203d36c3f88d039fb344340ac9b7fa86e6372cba`, kernel
`150247051`, version `1`. Python 3.13.18 / NumPy 2.1.3; study wall 17.979 s.
The source/version/account/manifest-bound selected artifacts were recovered,
and all 455 extracted archive members matched the original execution manifest.
See `ARTIFACT_RECOVERY.md` for exact source and artifact hashes.

Two development seeds, shared/conflicting task conditions, and five trained
arms produced 20 models. All 20 passed cold receipt replay and fresh inference.
Mean final A/B/C MSE:

| Condition | Continued factor | Replay factor | Context-conditioned monolith | Fixed experts | Adaptive split |
|---|---:|---:|---:|---:|---:|
| Shared | .0175733 | 1.47536e-11 | 7.11485e-20 | 2.17511e-8 | 2.65976e-7 |
| Conflict | 1.432397 | .725982 | 2.37222e-19 | 6.46246e-7 | .00167631 |

The direct monolith receives the same visible context, has 39 parameters versus
42 for private rank-one experts, and represents the same task-wise linear
functions. Its advantage must remain in the qualification. Adaptive training
CPU was approximately 406–410 ms versus 217–219 ms for this monolith.

Exact-KV, numeric-token BM25 and nearest-record controls are retained. Unseen
exact keys abstain; zero-filled errors are separate diagnostics. Numeric-token
retrieval does not constitute a strong language retrieval benchmark.

The local reference execution uses the same two seeds and source archive; it is
not additional independent evidence. Its maximum MSE difference from recovered
cloud results was 1.78e-15. CPU measurements differ across the two environments.

## Function-space mechanism repair

For a factored scalar predictor `w = U v`, let `g` be the gradient with respect
to `w`. Simultaneous factor SGD gives exactly

\[
w^+ = w-\eta(UU^T+\|v\|^2I)g+\eta^2g(w^Tg).
\]

Consequently, even a private rank-one head has a parameterization-dependent
preconditioner and a second-order term. `private_function_step` instead performs
the direct update in `w` and lifts the result to `U=w_new, v=1`. Bias is updated
with the same objective. The operation refuses a shared owner; old functions are
unchanged. Real materialization MAC and committed ndarray payload writes are
reported separately.

Tests compare all effective weights, biases and predictions against direct
linear SGD after 24 interleaved updates, and verify checkpoint/optimizer resume.
The corrected paired development run passed 20/20 cold next uses. Conflict MSE
fell to 2.03e-11 for adaptive splitting; fixed experts reached 3.13e-19 and the
monolith 2.37e-19. Shared-task negative results remain: continued-factor error
rose to .06353 and adaptive error was 5.76e-7. Gauge changes are not uniformly
beneficial for subsequent shared-factor optimization.

This was an engineering repair designed during the research. It is not counted
as an automatically discovered recursive improvement.

## Useful differentiation with an observed prior

The next experiment uses d=64, two old tasks with 128 training rows each, and
16 training rows for each new task B/C. The rank-two prior is fitted from noisy
old-task observations only. True latent axes never enter the learner. Cholesky,
triangular solves, dense products and scalar solver operations are explicitly
accounted; there is no opaque uncharged library solver or hidden retry ridge.

Development used seeds 11/23. The confirmation plan was frozen before that run
and uses eight independent seed groups: 101, 211, 307, 401, 503, 601, 701, 809.
Every final model was sealed before confirmation rows were generated.

| Source relation | Fixed learned rank two | Private minimum norm | Adaptive shared/private |
|---|---:|---:|---:|
| Shared | .00350597 | .76859206 | .00350597 |
| Conflict | 1.17934100 | .73074613 | .73074613 |
| Mixed | .59322139 | .71187744 | .37112133 |

Cells are mean clean-target MSE across new B/C tasks and eight seed groups.
There are 72 trained models, not 72 independent population samples. All 72
preserve both old functions exactly and pass cold fresh inference. Mixed-case
improvements are positive in all eight paired groups against both fixed choices.

In the mixed case, adaptive storage is 203 FP64 parameters, versus 260 for the
same selected functions stored densely. The dense equivalent has cheaper
inference for shared rank-two tasks. This is a storage/inference tradeoff.

An ordinary constrained selector was replayed on exactly the same proposals and
development observations: all 48 decisions and all 48 arithmetic charges match.
This replay is not another training run. The successful mechanism is conditional
multitask transfer plus model selection, available to conventional models too.

For isotropic Gaussian inputs, fixed observed orthonormal prior `Uhat`,
`w=Uhat*a+r`, `tau²=||r||²`, and independent observation noise variance `sigma²`,
the expected clean test MSE of projected OLS is

\[
\tau^2+(\sigma^2+\tau^2)\frac{k}{n-k-1},\qquad n>k+1.
\]

Projection and residual features are independent, so residual signal contributes
to effective noise in the k-dimensional regression. This formula explains both
transfer and negative transfer; it does not describe private selection or an
arbitrary non-Gaussian foundation-model representation.

## Two learned improvement-program generations

`Program` allocates shared/private training rows and development rows, may stop
after a TRAIN residual probe, and may damp the private minimum-norm function
update. The private-scale gene actually changes weights. Two bounded mutation
rounds evaluate 12 programs on four meta-training seed groups. Separate
meta-validation uses four other groups. Every failed/rejected candidate remains
in the archive and cost ledger.

- g0: fit both choices with 16 rows, validate with 128 rows.
- g1: learned TRAIN residual threshold .2; otherwise retain g0 allocations.
- g2: retain that threshold, reduce development allocation to 32 rows.

Allocations of 8 private rows, 12 private rows, 8 shared rows, 16 development
rows, and the aggressive .8 threshold failed at least one declared quality gate.
The .75 private update scale was evaluated but not selected. A 12-row shared
fit passed the gates but was not the cheapest admissible choice. These negatives
are preserved in `OUTER_SEARCH.json`.

The ordinary control independently repeats all 12 programs from the identical
initial systems and observations, then applies ordinary constrained finite
search. All 192 candidate-case fitted digests, initial digests and metric sets
match. Separate ordinary meta-validation also selects the same g2 program.

The frozen confirmation has eight new seed groups and three previously unseen
input families: correlated Gaussian, standardized Student-t with five degrees
of freedom, and Rademacher. Residual mixture values also change. Every g0, g1,
g2 and ordinary-search model starts from the same observed old-task checkpoint
within its case. All 96 fitted models are sealed before outer confirmation
labels are generated; all 96 pass cold fresh inference. In all 24 paired tasks,
g2 and g0 have exactly equal confirmation errors. Mean clean MSE is .33554528;
observed noisy-target MSE is .34424787.

This is a finite two-level optimization result. The DSL and mutation mechanism
were hand specified; the outer optimizer does not recursively improve itself.

## Corrected cost, cold recovery and resident use

The first frozen run also computed a TRAIN residual diagnostic for g0, even
though g0 never uses that value. That 2,080-MAC probe is an unnecessarily weak
cost baseline. The original evidence remains intact. Commit `9d070a8c` skips it
when the threshold is absent and reexecutes the already frozen programs without
new selection or new efficacy observations.

| Frozen program | Adaptation MAC/task | Algorithm parent CPU ms | Fit + checkpoint parent CPU ms | One specified cold-cycle wall ms | Resident parent CPU ms/operation |
|---|---:|---:|---:|---:|---:|
| g0, corrected | 45,435 | 1.309 | 5.365 | 238.3 | 1.216 |
| g1 | 25,871 | 1.216 | 4.679 | 235.6 | 1.223 |
| g2 | 16,511 | .933 | 4.085 | 241.3 | 1.244 |
| Ordinary search | 16,511 | .906 | 4.297 | 240.9 | 1.237 |

These are descriptive local-host timings, 48 repeated measurements per arm,
balanced over all 24 arm orders and two repetitions of the same 24 tasks.
All 192 reexecuted fitted digests match the original sealed models. Each specified
cold cycle includes fitting, all proposal checkpoints, original owner calls,
process restart, receipt replay and fresh use. It is not a normal resident-use
latency estimate. Child CPU is separately recorded; aggregate threaded CPU can
exceed elapsed wall time.

The resident phase uses an already opened owner and loaded model, new operation
IDs and distinct deterministic numeric inputs. All 9,216 operations actually
invoke the feature backend and commit. No foundation model is loaded in this
numeric benchmark. Resident compute is equivalent because the selected deployed
functions are the same. The measurements support a local adaptation CPU reduction,
not an end-to-end cold or resident speed advantage over ordinary search.

Corrected g2 adaptation savings are 28,924 MAC/task, about 63.66%. The actual
original outer search, meta-validation and common initial-system fitting cost
81,947,620 MAC. Ordinary control reexecution plus its validation separately cost
44,798,948 MAC; initial systems were physically built once and shared equally.
No previously spent probe or rejected candidate cost is erased.

At the corrected held-out mean savings, a MAC-only illustrative break-even is
2,834 subsequent tasks from the same workload distribution. The 24 measured tasks
save only 694,176 MAC, leaving 81,253,444 MAC of unamortized outer cost. This does
not include a monetary or energy conversion, and does not guarantee the same
distribution persists. Cost-reexecution and verification work is separately
archived as research overhead, not new independent efficacy evidence.

## Safe directions for reducing search work

For a fixed prior, independent isotropic Gaussian new inputs, linear targets and
homoscedastic Gaussian noise, the shared OLS training residual satisfies

\[
\frac{\mathrm{SSE}}{\tau^2+\sigma^2}\sim\chi^2_{m-k}.
\]

A lower chi-square quantile gives an upper confidence limit on effective
variance. That alone does not bound the error of the particular fitted head:
coefficient-estimation uncertainty still requires a confidence ellipsoid or an
independent validation bound. A data-dependent policy making many stopping
decisions also needs an explicit multiple-decision or sequential error budget.
The exact chi-square law does not cover the correlated/t5 confirmation families.
Low TRAIN residual therefore cannot be treated as distribution-independent
permission to skip an alternative fit. With only 16 rows, conservative absolute
risk guarantees can be too loose to save useful work.

More direct engineering opportunities are cached observed projections, prefix
Gram/factorization reuse, and verification that old function arrays and their
implementation identity are unchanged. Those can avoid repeated old-task
forward evaluations. Every conventional baseline must receive the same caches;
construction, memory, invalidation and hashing costs must remain in the ledger.
These are proposed next mechanisms, not completed benchmark claims.

## Real software integration contract

`load_software_panel` accepts only source-separated TRAIN or development JSONL
with schema `hepta.software-feature.v1`. Confirmation is evaluator-only.
Task IDs never route heads; the visible numeric/sequence/text context does.
`BoundSoftwareBank` binds model state and final inference to the exact eight-key
encoder identity, including weights, tokenizer, public-view prompt template,
hidden layer, normalization and execution-backend hash. No implicit projection
or whitening is applied. The current feature-width envelope is 1..1024.

`fit_stable_budget`, training-checkpoint restore and `qualify_next_use` expose the
callable integration path; see `SOFTWARE_INTERFACE.md`. Rate backtracking uses
TRAIN losses only and charges every attempted update, including failed attempts.
Returned scores are raw goal-error regression values, not calibrated probabilities.
Unknown and untrained contexts refuse prediction until explicitly admitted/fitted.

The first actual foundation-model software job failed before any forward pass
with a tokenizer/config `AttributeError`. Its recovered 756-byte failure JSON is
an explicitly weaker unmanifested diagnostic, not completed software efficacy.
Provider `COMPLETE` alone likewise does not establish internal experiment success;
helper receipt v3 separates provider completion from the artifact's own outcome.
The next substantive gate is actual source-separated software feature retention.

## Reproduction and evidence index

Run from `scripts/` with Python >=3.10 and NumPy. For example:

```bash
python -m hepta_cells.subspace_study --plan ../qualification/cell-retention-closure-20261207/SUBSPACE_CONFIRMATION.json --output /tmp/subspace-new-run
python -m hepta_cells.improvement_study --plan ../qualification/cell-retention-closure-20261207/FINITE_IMPROVEMENT_PLAN.json --output /tmp/improvement-new-run
python -m hepta_cells.improvement_cost --evidence /tmp/improvement-new-run --output /tmp/improvement-cost-new-run
```

Each output is create-only. Reproduction after the baseline-probe correction
has a different source hash and corrected g0 accounting; it must not overwrite
the original v1 run or be counted as independent source groups.

| Evidence directory under `/workspace/scratch/ca1a004c2239/` | Manifest SHA-256 |
|---|---|
| `retention-dev-functional-v2` | `94bb4050d206dd0b2c7ca38ac070d8555d7fc8f0477b7ceab6799d1305fd575b` |
| `retention-subspace-confirmation-v1` | `bdf3bc8d543f7bd9cc8ec69c62f15455bf374bb7ed60a8327e8c3723cf5d3db4` |
| `retention-finite-improvement-v1` | `359c98f2b93562f4e706f864ce02b6497b7032294ef3fe9f7a8212f621725b57` |
| `retention-finite-improvement-timing-v1` | `d5fd4d57119d083a7f7678d7d83db90ffa6d0c8443c56114840b4eb9af125e37` |
| `retention-finite-improvement-timing-v2` | `f7a819c6672148681d8c241063ad193ceed7abbfe72cc6ad82a6872fa30a3aa9` |

Twenty-six focused retention, software-binding, optimizer, subspace and finite
improvement tests passed in 9.968 s before the agreed remote formatter step.
No Rust source was changed, and no branch was pushed or merged by this worker.
