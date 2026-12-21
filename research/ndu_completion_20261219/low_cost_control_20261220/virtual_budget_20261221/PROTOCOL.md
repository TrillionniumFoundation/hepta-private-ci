# Virtual actor budget, physical execution budget

This is a new, zero-update mechanism diagnostic on previously used development
data. It changes the actor's remaining-budget coordinate explicitly. It does not
modify or replace any frozen active-budget source, model, original result, static
selection, external-writer experiment, or test-set result. Source and provenance
freeze precede qualification; qualification precedes all formal execution.

## 1. Fixed intervention and units

For every dynamic actor, feature index 92 is `(18000 - spent) / 18000`. The
physical integer budget B still controls admission, legal action masks, next
actor/STOP reservations and the complete path ledger. `spent` includes every
executed dense Linear call in the stated micro-model, including actor calls.
No weights or biases are transformed. No frozen module is monkeypatched.

The new feature is constructed explicitly in `virtual_control.state_features`
and `decisions`; `virtual_single_path` executes only selected refiners. A
read-only generator proxy independently observes real generator calls, image
state and RNG consumption. It does not replace any generator method or operator.

Base generation costs 5,792 MAC, text refinement 3,200 and image refinement 4,928.
Each low-cost actor call costs 288; each original actor call costs 1,536. One
refiner requires a second actor/STOP decision; two refiners terminate without a
third actor. Thus dynamic STOP/T/I/TI/IT costs are respectively:

| Actor | STOP | T | I | TI / IT |
|---|---:|---:|---:|---:|
| 288 MAC | 6,080 | 9,568 | 11,296 | 14,496 |
| 1,536 MAC | 7,328 | 12,064 | 13,792 | 16,992 |

Admission refusal occurs before any neural call. It is not a free complete STOP.
The virtual coordinate cannot authorize an otherwise infeasible physical action.
In particular B=8,992 admits static T but neither dynamic T. This experiment
does not solve that structural difference by removing controller costs.

There are no additional Linear dispatch operators in this implementation:
`additional_dispatch_linear_macs=0`. Python feature construction, masking,
dispatch, nonlinear operators, tracing, validation, RNG and IO still take work.
They are outside this MAC ledger and are not claimed free in time or energy.
No old wall-time result is transferred to this new strategy. A different
resource unit or added hard-resource operator requires a new contract.

## 2. Frozen models, inputs and candidate grid

Use the three existing joint generators, eighteen retained raw/preconditioned
linear actors and three original actors. Seeds are 1103, 2207 and 3301. Modes
remain their already selected greedy modes. No optimizer, retraining, new
hyperparameter selection, new samples or additional data acquisition is allowed.

Reuse train 1,078 and validation 359, in the exact order of the published
`active_budget_run/prepared` artifacts. Both splits were already used for
development. Neither constitutes unseen validation. No external or test input
or target is read, copied into this experiment or scored.

Budgets are fixed to 5791, 5792, 6080, 7328, 8992, 9568, 10720, 11296, 12064,
13792, 13920, 14496, 16992, 18000. Prices are 0, 1e-6, 2.5e-6, 5e-6, 1e-5,
2.5e-5 and 1e-4 per Linear MAC; the primary price remains 5e-6.

All seven dynamic policies are retained: raw/pre × confidence/state/blind and
original. All five static routes remain comparison candidates, using their old
saved metrics and old per-budget/per-price validation selections unchanged.
The original static selection file is copied byte-for-byte, including its old
source identity. It must not be relabelled as a new selection.

## 3. Qualification before formal execution

Only the first two old training inputs are used for neural qualification. The
qualifier preserves complete gzip records, report, stderr/stdout and exit status,
including the first failure. It does not inspect target arrays or hash target
files. No failure is followed by a silent source change or replacement run.

Qualification checks every integer B from 0 through 18,000 against independent
complete-route accounting for both actor costs. Actual paths at all fourteen
budgets cover seven trained policies, rejected requests and fixture routes.
Every actual trace checks both virtual and physical remaining quantities,
physical masks, STOP responsibilities, actual layer inventory, exact integer
cost, selected payload and text-only RNG consumption. Boundary fixtures use
fixed synthetic linear actors; they are never trained or added to formal policy
comparisons.

For low-cost B≥14,496 and original B≥16,992, compare the whole terminal law and
all common actual output fields with the same actor at old B=18,000. This includes
token, image, route, spent/MAC, decision trace/probabilities, masks, layer calls,
samples, forced-stop status, actor arm and mode. Exclude only physical `budget`
and new annotations `feature_budget`, `additional_dispatch_linear_macs` and
`trace[*].physical_remaining_units`. Those metadata necessarily differ.
Every B=18,000 case is included. A numerical mismatch is a failed qualification,
not something erased by a theoretical equivalence statement.

## 4. Exact laws and paired same-budget comparisons

The frozen generator computes the same 69 potential-state catalog chunks as the
old diagnostic, at batch size 64. All saved probability/image/token arrays must
equal the old catalog element-for-element before virtual decisions are used.
This offline catalog is not an actual low-budget path and is never charged as one.

Only occupied actor nodes are evaluated. Unoccupied nodes retain action -1.
Each resulting 320-leaf law must have unit total mass, nonnegative finite mass,
and exactly zero mass on paths exceeding actual B. Compare with the old
actual-B-feature law for every admissible policy/input; retain total-variation
distance. Complete-menu laws and occupied decisions must equal old 18k exactly.

There are 588 requested dynamic split×seed×budget×policy cells: 498 complete and
90 refused. Complete dynamic policy-input laws total
`(6×12 + 11) × 3 × (1078 + 359) = 357813`, containing 114,500,160 leaf-mass entries.
Static metrics are reused, not recomputed; the combined twelve-policy summary
therefore has the same 1,008 cells as the baseline, with explicit reuse markers.

Scoring is a separate target-reading role using the unchanged joint text/image
reward. Save per-input G, MAC, accuracy, weighted MSE and route probabilities.
Retain all paired ΔG, ΔMAC and ΔJ versus both the old same-budget dynamic policy
and the frozen selected static. Report all prices, seeds, budgets and negative
outcomes. No bootstrap, confidence interval or new generalization claim is made.

## 5. Actual paths, static reuse and equality scopes

Execute only raw_confidence, pre_confidence and original on the 359 existing
validation inputs. Their 12, 12 and 11 admitted budgets give
`(12 + 12 + 11) × 3 × 359 = 37695` new actual paths. Each uses batch size one and
`SeedSequence([20261220, seed, input_id]).generate_state(1, uint64)[0]`.
Greedy actor choices consume no RNG. Every selected payload is checked against
its law leaf, including sampling probability and integer cost. The new driver
also compares its token/image/route/MAC with the old same-budget saved payload.

At complete-menu budgets the new path's common scientific fields are compared
against all 3,231 retained old 18k dynamic traces, without executing old paths
again. Expected successful complete-menu path comparisons are 8,616. New
physical-budget metadata remains distinct and is retained.

The old selected-static 14,001 paths are referenced through frozen manifests;
they are not regenerated or rescored. Sampled path scoring is separate from the
320-leaf expectation and never substitutes for it. The sample count is not a
count of independent research inputs.

## 6. Prespecified analysis and theoretical limits

Record paired per-seed/per-input effects versus the original coordinate and
selected static for all seven prices. Also report the mean over the same input's
three fixed seeds. Save the per-input primary-price differences and signs without
treating floating-point-sized differences as statistical significance.

For each adjacent admitted budget pair, report its own absolute G/MAC/J change
and whether the complete dynamic route menu changed. With the virtual feature,
unchanged dynamic menus must give exactly equal saved metrics. This does not
imply unchanged differences versus static: static's menu can improve earlier.
Complete-menu metrics must equal the old same policy's B=18,000 metrics.

Compute the fixed-B upper envelope of fixed candidate validation-mean affine
lines G−λC. It is not a per-state realizable optimal controller, a proof of global
NDU optimality, or a multi-budget training result. Newly available actions may
lower the value of a frozen greedy actor; retain such results. The accompanying
THEORY_ZH.md states physical safety, conditional 18k equivalence, same-menu
invariance and the single-budget linear-coordinate identifiability limitation.

## 7. Identity closure, role scopes and execution order

`common_virtual.py freeze` binds all ten new sources/documents, all eleven old
active-budget sources plus their original SOURCE_FREEZE, nine retained parent
dependencies, thirty-four original data/model/selection assets, and every file
in the seven pinned old stage manifests. Old artifact bytes must also match
their original manifest hashes before being accepted into the new freeze.

The active-budget source freeze remains
`7966f6ef71e5835d242f3ac17dee343d5a06af5b3bb3079642641326c6a0f74b`.
Every executable source verifies its role's immutable dependencies before and
after work. Qualification, law export, path export and analysis exclude four
raw target-bearing identities: the original bundle train/validation-target files
and the prepared train/validation-target files. They may hash already published
derived scores for provenance, but do not use targets in model decisions.
Scoring and the one-time identity freeze include the complete identity closure.
An orchestration wrapper must preserve these same scopes and record its own
before/after checks; complete archive checks must separately disclose target-byte
hashing. Never describe an entire target-inclusive wrapper as target-blind.

After both independent source review and Git publication, use the same model
arguments `--bundle BUNDLE --raw-training RAW --pre-training PRE --baseline OLD`
on every command. Each output directory must be new. Execute serially:

1. `qualify_virtual.py ... --output NEW/qualification`.
2. `laws_virtual.py export ... --qualification NEW/qualification/report.json --output NEW/law_export`.
3. `laws_virtual.py score ... --export NEW/law_export --output NEW/law_scores`.
4. `paths_virtual.py export ... --qualification NEW/qualification/report.json --export NEW/law_export --output NEW/path_export`.
5. `paths_virtual.py score ... --paths NEW/path_export --scores NEW/law_scores --output NEW/path_scores`.
6. `analyze_virtual.py ... --scores NEW/law_scores --paths NEW/path_scores --output NEW/analysis`.

Use the recorded Python 3.12.16 / NumPy 2.3.5 profile with
OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1 and
PYTHONDONTWRITEBYTECODE=1. Preserve actual versions and logs rather than assuming
them. Stop at the first nonzero exit or identity anomaly; retain all original
partial artifacts. Only identity freezing and AST/static checks occur before
publication. No formal generator, actor, qualifier or scorer is run early.
