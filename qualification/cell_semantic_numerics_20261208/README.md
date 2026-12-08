# Semantic cross-entropy tail correction

This follow-up uses base `1aab1dd728135447561a6ee218a0a87b446aee95`, the first temporal-objective repair commit. It does not change that commit's evidence or rerun its temporal training tests.

## Actual failure and controls

The actual `LocalObjective.loss_and_gradient` implementation returned zero loss and zero correct-class gradient for a correct binary logit margin of 40, despite the representable loss `4.248354255291589e-18`. With logits `[40, 0, 0]`, the omitted loss and negative gradient were `8.496708510583178e-18`. The positive other-class gradients remained nonzero, so this was not an unknown-label or empty-example case.

The frozen plan also included a representable common logit shift, a one-category objective, and a confidently wrong class. All three controls already passed the original implementation and remain correct. The probe is an actual call to the repository objective with an independent scalar `log1p` oracle; it performs no training and no model-provider call.

The repair evaluates the target category against the combined mass of all other categories. Its loss is `softplus(log_mass_other - target_logit)`, its target gradient is minus the total probability of the other categories, and the remaining gradients use their conditional probabilities. A one-category objective has exact zero loss and gradient. MSE and the head optimizer are unchanged, and the semantic package acquires no dependency on the temporal models.

## Validation and the dtype review correction

Before the repair, seven focused tests produced two assertion failures and five passes. After the first repair, the same seven passed. These include six objective cases/checks and the preexisting non-temporal SQLite owner execution/replay test.

Independent read-only review then identified a new compatibility problem in that unpublished intermediate implementation: an integer logit array would retain an integer dtype after shifting, and assigning `-inf` to its masked copy would fail. The final implementation converts the already shifted values to float64, retaining the former subtraction behavior and permitting the mask. A separate recorded correction plan and one new int64 regression cover this issue.

Final validation passed **8/8** focused tests in `0.042436540` seconds inside the runner (`0.129772171` seconds for the command). It made 32 objective calls and zero head-gradient-step calls. The owner test used exactly three identity-feature callbacks and then replayed its seven committed operations through a reopened SQLite connection; these are not LLM forwards or new efficacy samples.

The first temporal commit's 14-test gate and this follow-up's 8-test gate are different scoped runs on their recorded source versions. They are not presented as a single 22-test run or independent replicates. No temporal `fit_step` calls were added by this follow-up.

The actual repository `just fmt` returned 0 after final validation in `0.264251550` seconds, leaving both final files byte-identical. `git diff --check` passed. An earlier formatter wrapped one test assertion; its before/after hashes and the intermediate tested bytes are retained. No behavior tests ran after the final formatter. The exact scripts lockfile and historical frozen-artifact policy were used in an isolated checkout; this is not whole-repository or hosted CI validation.

## Scope and evidence

All original/intermediate/final source identities, frozen plans, before/after JSON, test logs, runner code and formatter results are preserved in `originals.tar.gz`, with its size and SHA-256 in `SOURCE_MANIFEST.json`. Python was 3.12.16 and NumPy 2.3.5.

This closes these specific representable loss/gradient cancellation failures. It does not establish improved task success, calibration, generalization or RSI. It also does not guarantee sensible behavior for every extreme dtype/value combination: preexisting integer subtraction overflow and extreme floating differences are separate from this change's stated contract.
