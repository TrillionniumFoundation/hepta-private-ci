# R17: conditional retry composition from historical marginal outcomes

Frozen before computing this experiment's composition results on 2026-12-14.
The panel and R14/R15 results were previously exposed during development. This
protocol freezes a new analysis; it does **not** create a fresh confirmation set.

## Input and new question

Use the unchanged R14 `outcome/panel.json` from Hepta commit
`4740b5d39213ee9e807586de92b5119c446a5e18`:

- Git blob: `b778ab2793c042bfe87b1a292a2d5435dd581f56`.
- SHA-256: `ea9b1a0a899c99fe90b2fc356685d443634158889e5d6f8d8882d0a76a721102`.
- 278 tasks, four configurations, four `(success, assistant_turns)` observations
  per configuration. No new model calls or new training data.

R15 already optimizes source-query trees and establishes limited-trial
complementarity ambiguity. Here the new object is **terminal task retry**:
after A fails, run B, with an explicit verifier and reset contract. Separate
success/cost marginals do not identify the retry outcome. Trial indices alone
do not establish a common random seed or a valid cross-configuration coupling.

## Contract and objective

Each attempt is a typed, isolated task execution with comparable initial state,
success meaning, outcome units, and configuration version. A retry requires a
read-only/draft execution or a valid reset/rollback contract. An archive evaluator
knowing the answer is not an available runtime failure verifier.

Use the inherited proxy `cost = min(assistant_turns, 64) / 256`. It omits actual
tokens, model pricing, communication, latency, verification and reset costs.
For derivation only, a perfect gate gives
`U(A->B) = Y_A - C_A + (1-Y_A)(Y_B - C_B - rho) - v`, where `rho` is additional
reset/retry overhead conditional on retry and `v` is the additional gate cost.
Singles do not pay these *additional* composition overheads. The hard budget is
at most two attempts; it is not a measured wall-clock or dollar budget.

Prespecified overhead grids: `rho in {0, 1/64, 1/16}` and
`v in {0, 1/256, 1/64, 1/16}`. Zero denotes an idealized envelope, not a deployed
free verifier. Gate error is not fitted: report a conditional sensitivity bound
using `(1 + 1/4 + rho) * error_probability` and the observed pair-use frequency.

## Uncertainty sets

For each task, preserve the four marginal `(success,cost)` atoms of each
configuration. First compute the sharp lower and upper net utility over every
coupling of the selected pair's empirical marginals. A four-atom assignment
argument reduces endpoints to sorting B's utility and counting A's failures.
Enumerating all 24 permutations independently checks this calculation.

Across tasks, the primary uncertainty set is **rectangular**: each task may
choose its own pairing. Its aggregate interval is sharp in that set. Also
report a distinct conditional model: one common first-slot-to-retry-slot
permutation is shared by every task of a selected policy, enumerating all 24
possibilities. No shared-seed evidence currently justifies choosing this smaller
set. Neither set measures executed retry trajectories.

## Frozen selection and evaluation

Candidates are four singles plus 16 ordered pairs, including repeated A->A.
Only domain is available for deciding a policy. For each held-out owner, exclude
all of that owner's tasks, average each remaining owner's task scores, then
average remaining owners in the same domain. Use exact rational comparisons.
Break ties by fewer maximum calls and then lexicographic configuration names.

Five selectors, recomputed separately at every overhead-grid point:

1. `single`: best training mean among the four singles.
2. `repeat_robust`: best lower endpoint among singles and four A->A retries.
3. `robust`: best lower endpoint among all 20 candidates.
4. `independent`: best product-marginal score among all 20 candidates.
5. `identity`: best same-index score among all 20 candidates.

Primary evaluation is the 87 observed owners in airline and retail. The 114
telecom tasks lack owner identifiers: give a separate leave-one-task-out appendix,
never call it owner-held-out. No task labels or costs from a held-out group enter
its policy choice. Prior exposure of this entire panel remains disclosed.

Report task-weighted, owner-weighted and per-domain scores; rectangular and
common-permutation bounds; arbitrary identity and independence point values;
expected call counts; policy frequencies; and paired differences from `single`.
Because the single baseline is coupling-free, those difference intervals need
no extra cross-policy coupling assumption. Count positive/zero/negative
owner-level lower differences. Do not report a new-data confidence interval.

## Independent verification

Verify sharp endpoints against all 24 pairings for every task, ordered pair and
retry overhead; exact arithmetic, ties, no-failure/all-failure cases, arbitrary
trial reindexing, group exclusion and input hash preservation. Include a strict
same-marginals counterexample with opposite signs of retry benefit. Verify the
gate-error inequality pointwise for all binary outcomes and gate decisions.
Report failures without tuning the frozen method to the held-out results.

The deliverable is a conditional composition certificate and a historical
stress test. An endpoint above a baseline closes a finite empirical inequality,
not actual agent execution, fresh generalization, automatic circuit formation,
or production Proof-of-Useful-Work eligibility.
