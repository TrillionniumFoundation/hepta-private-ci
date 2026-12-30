# Complementarity confirmation results

Protocol was published at `0882ee8621f386cc7ce9dad8c63872af956b6c46` before the official run. Its manifest SHA-256 is `99c3c6b96a67857e6a35021caa5339f7c22d55521a5121a42a827fe246308d83`. All 48 condition model sets and 529 training/source files were frozen before confirmation; freeze SHA-256 is `703533f3556f5cee992f180fd37ff6014ca3088ea248a6a2fda51c547c5a8ba1`.

## Main result

The original learned MEM/PRED kernels now have an identifiable complementary effect on the specified constant-mode task at the trained delay. This finite result closes the old six-cue fixture’s identifiability gap. It does not show general seven-role differentiation or RSI. Constant-mode delay transfer and the switching class have failures that remain in the result set.

The flat same-kernel control produces exactly the same probabilities and all 393,216 physical choices. There is therefore no modular-architecture superiority result. The informed filter reaches 100% on the observable classes, with an explicitly supplied dynamics/sensor prior unavailable to the generic learned GRU.

## All prespecified groups

Each row contains 12 fitted-seed evaluations and 49,152 held-out episode rows. Percentages are descriptive pooled means. The pass column requires both prespecified lower bounds to exceed the 10-percentage-point practical margin.

| Class / delay | Joint % | MEM erased % | PRED reset % | Given-physics filter % | Both contrasts pass | PRED factual NLL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| constant_mode / 8 | 100.0000 | 50.0671 | 50.2096 | 100.0000 | 12/12 | 0.001263 |
| constant_mode / 16 | 93.9575 | 49.9349 | 50.2177 | 100.0000 | 11/12 | 0.250123 |
| observed_switch / 8 | 82.1167 | 50.6063 | 49.8678 | 100.0000 | 9/12 | 1.675062 |
| observed_switch / 16 | 59.3872 | 49.7498 | 50.1241 | 100.0000 | 2/12 | 2.944150 |
| hidden_goal / 8 | 49.8678 | 49.6948 | 50.4598 | 49.8637 | 0/12 | 0.002718 |
| hidden_goal / 16 | 49.9146 | 50.1180 | 49.9064 | 49.9084 | 0/12 | 0.102799 |
| hidden_mode / 8 | 50.2136 | 49.9512 | 50.1322 | 49.9512 | 0/12 | 2.570817 |
| hidden_mode / 16 | 50.2360 | 49.9247 | 50.1221 | 49.9247 | 0/12 | 2.693500 |

At length 8, constant-mode parent accuracy is 50.0671%, MEM-only is 49.3795%, and PRED-only is 50.0671%, while joint fitting reaches 100%. Unrelated-goal and refitted-prior controls remain near chance; reversing physical action binding gives 0%. The task’s two source signals therefore affect the final decision, and both fitted components are used.

At length 16, constant-mode seed 27073 falls to 55.4932%; it fails the prespecified two-lesion criterion. The constant-mode mean of 93.9575% must not hide this failure. Switching at length 8 ranges from 57.0068% to 99.9268%; at length 16 it ranges from 44.1406% to 76.6846%. Only 2/12 switching conditions pass both contrasts at the longer delay.

Hidden-source groups stay near 50% accuracy, as required by the missing-information boundary. However, hidden-mode PRED factual NLL is 2.570817/2.693500 at delays 8/16, much worse than the uninformed binary NLL of log(2)≈0.693147. Its learned confidence is overconfident, even when accuracy alone appears innocuous. The given-physics filter stays uninformative in that condition.

## Statistical meaning

There are 12 initialization seeds, four synthetic task classes, 48 fitted conditions and 96 condition/delay evaluations. These are not 48 independent outer RSI lineages or independent real-world sources. The 192 paired Hoeffding comparisons have a simultaneous one-sided radius of 0.06348146431297269. Other controls, pooled means and between-seed ranges are diagnostic; no extra retrospective significance claim is added.

## Preselected owner-integration candidate

The candidate was fixed before confirmation: `constant_mode-27011`, delay 8. It succeeds on 4,096/4,096 rows. MEM-erasure performance is 2,020/4,096; the paired gain is 50.683594 percentage points and lower bound 44.335447 points. PRED-reset performance is 2,091/4,096; gain is 48.950195 points and lower bound 42.602049 points. Flat-probability difference and candidate-order mismatch are both zero. This passes the finite preregistered criteria.

The corresponding exact component identities and checkpoint/evaluation hashes are in [QUALIFICATION.json](evidence/local_run_01/QUALIFICATION.json). That receipt does not grant adoption authority. The separate owner integration must bind these identities, commit the pair, restore state, and execute a later task. It may not reinterpret this qualification as permission for a switching environment or production use.

## Actual execution and evidence

Local CPU was used explicitly after the parent’s cloud routing attempt remained unavailable. Training wall/CPU was 176.862157336/149.773442607 seconds; confirmation was 33.137322933/32.240573962 seconds. Total measured official stage wall is approximately 210 seconds. These times exclude development, tool routing, packaging, and independent ownership/native integration. They are not a claim of 20-hour work or accelerator performance.

All 96 raw output arrays were independently recounted against their saved decisions and evaluator truth. All reported counts, both contrast bounds, and physical outcome labels agree. Flat action mismatch is zero over 393,216 rows. The fixed streaming prefix contains 768 episodes; its maximum logit difference from batch evaluation is zero, with prediction preserving recurrent state. This prefix uses original bound-state APIs and JSON round-trip, not persistent-owner recovery.

All original per-condition training files, model bundles/checkpoints, confirmation arrays and reports are retained in 48 condition archives. Every archive member was read back and SHA-256 checked. See [package manifest](evidence/local_run_01/MANIFEST.json), [raw metric recount](evidence/local_run_01/RAW_VALIDATION.json), [summary](evidence/local_run_01/SUMMARY.json), [execution receipt](evidence/local_run_01/EXECUTION_RECEIPT.json), and [mechanism derivation](DERIVATION.md). Both development pilots, including the unsuccessful fourfold update-budget increase, remain in development/.

## Remaining mechanism gap

The exact visible-information filter can solve switching while the GRU often cannot transfer it. This motivates a separately frozen nuisance-invariance intervention, with its task-specific prior stated and new confirmation data. It does not justify altering this completed protocol, dropping failed seeds, or describing more training alone as a solution.
