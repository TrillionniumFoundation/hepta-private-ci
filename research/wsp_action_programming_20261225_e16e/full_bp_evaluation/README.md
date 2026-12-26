# Frozen full-backpropagation baseline evaluation

**Completed once, exit 0:** 512 saved fresh2 worlds and all 177 original development worlds; 1,378 newly computed exact BP payoff PMFs; all 15 confirmation comparators, 14 development comparators and 60 secondary empirical-Bernstein comparisons. The measured run used **161.283867709 CPU seconds** and **348.312788056 wall seconds**, within the unchanged 360-soft/380-hard CPU and 480-second wall limits. The final static publication check used another 0.010606769 CPU seconds.

`RESULT.public.json` is the completed, sanitized summary. Its SHA-256 is `dbd5994068e71511c21451d1e318d84cd471fc4f80d61f32ba9698fd91edf647`. Complete cohort tables, exact or outward-enclosed scalar identities, paired differences and all 60 bounds are under `run1`.

## Empirical result

The four gates are expected payoff at least the comparator, pooled loss CVaR95 at most the comparator, expected calls at most the comparator, and strictly higher `J = mean - CVaR95/4 - calls/100`. The table summarizes conjunctions of all four gates; each entry holds under both learned and independent laws.

| Cohort | Against E6 | Against zero159 |
| --- | --- | --- |
| Original development177 | Pass | **Fail mean and J** |
| Fresh2 pooled512 | Pass | Pass |
| Fresh2 IID256 | Pass | Pass |
| Fresh2 OOD256 | **Fail calls** | Pass |

On OOD, calls relative to E6 increased by `0.05248164272253181` under the learned law and `0.05228455406131868` under the independent law. On development, mean relative to zero159 decreased by `0.009204202389554534` and `0.009539910765809179`, respectively. These failures remain in the completed result.

The 60 secondary bounds produced **two positive simultaneous lower bounds**, both for calls reduction against `teacher_occupancy_adam__base`, one under each law. There are **no positive mean-improvement lower bounds** in this family. The pooled equal IID/OOD mixture is the declared inference target; domain metrics are descriptive. There is no population CVaR or J claim, new bootstrap, combined primary/secondary 95% claim, or across-research-iterations coverage claim.

## Candidate and chronology

The candidate is the single frozen `full_bp_4287_adam4096` checkpoint. Its 4,287 editable words comprise W1, b1, the first three W2 rows and b2 entries, and 12 explicit risk coefficients. The parameter-word SHA-256 is `241581305a9e1de799f54e33388a98f241f41fac31cf4871fe4a0a332398e45c`.

Parameters were frozen at `2026-12-25T11:31:54.484437+00:00`. Root released fresh2 access at `2026-12-25T11:33:21.058182+00:00`. This evaluation froze its implementation before reading fresh2 data and admitted the checkpoint before input loading. Evaluation source-freeze SHA-256: `b5fa74f6f837696d7a9c8fc6bb5626e8543b62415d50f31f1272297c817718a0`.

All **689 worlds and 325,324 fee-augmented BP actions** were durably frozen at `2026-12-25T11:46:18.265726+00:00`, before reading saved comparator PMF files or computing BP independent-law PMFs. `run1/ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json` has SHA-256 `6d1c0a941ec5933f9684d60d46f972fa7d1350e15bbc3b28a65e44ea9dae5375`.

The root-owned `PROTOCOL.json` and `ACCESS_RELEASE.json` were not changed. The original 12-candidate family, 96 primary comparisons and primary bootstrap artifacts were not modified. Root's separate explicit dependency replay and retained historical provenance gap are separate evidence; this worker did not replay the primary experiment.

## Actual Actor and preserved numerical discrepancies

The unmodified original Actor ran on the updated checkpoint once for each of **310,621 physical states**: 233,637 confirmation and 76,984 development. Its first three continuation outputs plus the frozen 3-by-4 risk coefficients are authoritative. Renewal tables, confusion, all nonnetwork checkpoint fields and the original fourth-head parameter words remain unchanged. Terminal scores use the fixed analytic learned-posterior decoder, not the updated network's learned sigmoid.

Separate cross-checks used original `Actor.represent`, frozen `core.continuation` at zero extras, and frozen `core.decode` for every augmented row. There were **zero action mismatches**, but the F64 scores were not bit-identical: **640,152 raw continuation word differences** and **653,733 complete-score word differences**, each with maximum absolute difference `4.440892098500626e-16`. No tolerance erased these differences. Full Actor/core arrays and both actions remain in `run1/forwards`, linked by each action receipt.

Measured original `Actor.predict` CPU was 36.687215932 seconds. Total action generation and cross-checking used 121.025674362 CPU seconds; BP PMFs and comparator reads used 34.196182608; cohort statistics and secondary bounds used 5.494734015. The additional validation work is included in the total run cost.

## Exact metrics, inference and checkpoint cost

BP PMFs were computed with the pinned original exact risk recurrence under both saved laws. The 689 saved comparator PMF members were identity-verified and reused. No new worlds, entropy, transition laws, teacher policies, training updates or bootstrap draws were generated.

The cohort tables are `run1/COHORT_development.json`, `COHORT_confirmation_pooled.json`, `COHORT_confirmation_iid.json` and `COHORT_confirmation_ood.json`. Each contains every required comparator, all six metrics, exact gate decisions and BP-minus-comparator differences. `run1/SECONDARY_60_COMPARISONS.json` contains the full fixed family: 15 comparators × two laws × mean improvement/call reduction. It uses the pinned 80-bit dyadic moment and upward-root helpers, range widths 8 and 12, family alpha `1/20`, and log upper bound 8 verified by an exact positive rational exponential series above 2,400. The saved generator support bound was also checked during publication verification.

`run1/CHECKPOINT_ADMISSION.json` verifies all four frozen artifacts, 4,287 actual changed words, the exact joint delta radius and unchanged fixed fields. Delta transport is 34,296 bytes, the complete compressed updated checkpoint is 162,441 bytes, and the external risk coefficients occupy 96 bytes. Fit cost remains the separately recorded 10.865969008 CPU seconds and 4,096 encoder backward calls. Evaluation performed zero backward calls. Production physical edit price remains unknown; no deployment or production adoption is asserted.

## Execution and retained evidence

The executed evaluation command was:

```bash
python -B run.py --output run1
```

The runner refuses to overwrite an existing output directory. Reproduction requires the same verified original interfaces, frozen candidate and saved inputs supplied by their data owner, together with a separately authorized new output directory. `SOURCE_FREEZE.json` binds the implementation and external helper sources; `INPUTS.private.json` provides the private path mapping.

There was one evaluation attempt and no failed evaluation attempt or retry. A pre-freeze static style check rejected a single-character placeholder; its original source snapshot and failed/pass records are retained in `private_evidence` and `PRE_FREEZE_CHECKS.private.jsonl`. This occurred before scientific execution or fresh2 data access. Raw completed result, exact PMFs, full forward comparisons, manifests, source pins and `ATTEMPTS.private.jsonl` are preserved.

These results concern finite procedurally generated control models. The 4,287-coordinate nonlinear class contains the 159-coordinate affine class in real arithmetic, but the comparison uses different parameter counts and does not establish global Adam convergence or the inferiority of every training algorithm.
