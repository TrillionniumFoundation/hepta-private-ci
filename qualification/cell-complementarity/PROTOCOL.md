# Delayed goal and action-conditioned prediction: frozen protocol

## Scope and sources

The old six-cue closure allowed either MEM or PRED to determine every decision.
This study tests distinct information contributions of existing learned components,
including a declared switching challenge. It does not establish seven-role ability,
production operation, biological equivalence or RSI.

Unchanged upstream: `b98332e42a15986c576b7adbdaf6bd53a10c4d65`.
`UPSTREAM.json` binds all 51 Python sources in `hepta_cells` and `hepta_pred1`.
MEM uses `SemanticComponent.propose` / `SharedSemanticPool.train_candidate`;
PRED uses `TemporalKernel.train_candidate` and real GRU/BPTT/Adam implementation.
Artifacts retain original compatibility bundles/checkpoints. The encoder is a
numeric feature provider, not an LLM. Training records are experimental artifacts;
this runner does not claim production-owner admission of their observations.

## Task and derivation

Independent fair bits g,d in {-1,+1} denote goal and initial dynamics mode.
The initial 4-D cue is `g*code + N(0,.25^2 I)`. Each seed/family draws a norm-2
code vector, which is not supplied to the learner. MEM fits a two-class linear
head using cues and subsequently revealed TRAINING goal labels. Its logits are
retained during later observations. Retention is an explicit bounded circuit
operation, not a learned memory-write, retention or consolidation policy.

PRED receives `[past_action, observed_outcome, available_mask, visible_flip]`.
At the first event, randomized action a produces `d*a + N(0,.03^2)` calibration
feedback. Later actions are nuisance observations without outcome feedback. The
candidate action conditions the prediction head without rewriting observed state.
One randomized factual final action/outcome trains PRED; no unchosen final labels,
goal cues or goal labels enter its inputs. Truth is kept in named fields of the
same trusted-runner dictionary, not independently secured storage. Focused tests
change those labels while requiring all model actions/probabilities to stay fixed.

| Class | Mechanism |
| --- | --- |
| `constant_mode` | Mode remains fixed throughout the delay. |
| `observed_switch` | With probability .5, one visible event at a uniformly chosen later position reverses mode. |
| `hidden_goal` | Cue encodes an independent fair bit; true goal is unobserved, mode stays fixed. |
| `hidden_mode` | Calibration is unavailable/zero-masked; initial mode is unobserved and stays fixed. |

Final outcome is `y=d_final*a`; success is `y=g`; evaluator-only optimal action
is `g*d_final`. CTRL scores `q(a)=sum_z P_MEM(g=z|cue) P_PRED(y=z|history,a)`.
For probability margins m,p(a), `q(a)=.5+.5*m*p(a)`. Goal erasure makes m=0
exactly; physical action -1 resolves ties independently of candidate row order.
The margin formula avoids rounding-induced pseudo-differences for uniform goals.

For independent fair goal/mode, either bit alone permits success .5; both permit
success 1. This is an information statement, not proof that two Cell objects are
necessary: a flat model can compute the same function. More optimization cannot
recover an independent unobserved bit. Hidden-source classes remain in the report.
All classes are related synthetic mechanisms, not independent real-world sources.

## Arms and fixed budget

MEM has 10 parameters. GRU(input 4/action 1/output 2/hidden 8) has 410 parameters.
Per condition: 256 training episodes of length 8; 128 MEM SGD steps at .2; 256
PRED Adam updates at .02, gradient-norm cap 5. No per-seed selection, early stopping
or confirmation-guided adjustment. Arms receive the same data, subject to their
explicitly declared information interventions.

| Arm | Meaning |
| --- | --- |
| `parent`, `mem_only`, `pred_only`, `joint` | 2x2 unchanged-parent versus fitted-component ablation. |
| `mem_erased` | Retained goal probabilities replaced by .5/.5. |
| `mem_unrelated` | Independently drawn, identically encoded goal replaces true cue. |
| `mem_prior_refit` | MEM refitted with zero inputs; only a goal prior can be learned. |
| `pred_reset` | Fitted PRED parameters but recurrent observed state erased. |
| `pred_action_blind_refit` | PRED refitted and queried with candidate-action input zero. |
| `wrong_action_binding` | Prediction action sign reversed relative to physical execution. |
| `flat_same_kernel` | Independent identical optimization without Cell wrappers. |
| `given_physics_filter` | Learned MEM plus informed two-state Bayesian dynamics filter. |

The flat control independently repeats the identical objective, initialization and
updates and owns separate arrays. Equality is expected as a refactoring check.
It is not an independently optimized dense architecture or proof of equal cost.
No result may be claimed to outperform this matched functional baseline.

The informed filter is GIVEN exact transition, flip and sensor semantics. For mode
log-odds L: `L <- (1-2*flip)*L + mask*2*past_action*observed_outcome/.03^2`;
candidate outcome mean is `a*tanh(L/2)`. It reads visible observations, never latent
mode, true goal or future labels. Its extra prior distinguishes information
availability from GRU learnability. It is not a same-hypothesis/prior-matched
comparison or newly learned PRED. Smaller compute cannot establish a learning
speedup when supplied knowledge is omitted. Retain all receipts, failures, flat
training overhead and wall/CPU costs; these do not establish energy/deployed utility.

## Partitioning and confirmation

Official seeds: 27011,27017,27031,27043,27059,27067,27073,27077,27091,27103,27109,27127.
Four classes yield 48 separately fitted conditions. Each is evaluated on 4096 new
episodes at length 8 and 4096 at length 16: 96 conditions, 393216 episode rows.
Length16 is explicit transfer beyond training length and is retained on failure.

SeedSequence separates world,goal,mode,action,noise streams. Official train phase 1,
confirmation phase 2; development seed 901001 uses phases 90/91; tests use other
seeds/phase 100. All48 models and training artifacts are hashed in MODELS_FROZEN.json
before ANY confirmation episodes are generated. Confirmation reloads models and
rechecks hashes afterward. Source/protocol must be committed remotely before it.

Formal contrasts: joint-mem_erased and joint-pred_reset. Paired row differences
lie in [-1,1]. Across all 192 contrasts, a one-sided Hoeffding lower bound with
total alpha=.05 is `mean - sqrt(2*log(192/.05)/4096)`. Practical margin=.10.
Report all conditions, failures and hidden controls. Other arms/pooled means are
descriptive. Bounds concern episodes conditional on fitted models/this generator,
not all tasks or independent real-world sources. Episode count is not model count.

The integration candidate is fixed: constant_mode,seed27011,length 8. Its bounded
profile requires empirical accuracy>=.8, both contrast lower bounds>.10, flat
probability error<=1e-12, zero action-order mismatch. Failure does not allow another
seed. Adoption must bind actual candidate/source/profile/later consumer; this is
finite qualification, not production or general switching-environment approval.

## Development decisions retained before freeze

Pilot001 used 256 updates: constant mode 1.0 at both development lengths; switching
.537109375/.509765625; hidden controls near .5; total wall 15.512509588s.
Pilot002 used 1024 updates on identical development episodes: constant mode 1.0,
switching .564453125/.505859375, wall 62.118073530s. Fourfold budget did not close
switching transfer, so 256 updates retained. Both complete pilots/source snapshots
are preserved; neither is confirmation. The informed filter then reused UNCHANGED
Pilot001 models/episodes: 1.0 for both observable classes/lengths, hidden controls
near .5. This motivates keeping GRU switching failure visible instead of calling
it information-theoretically impossible.
