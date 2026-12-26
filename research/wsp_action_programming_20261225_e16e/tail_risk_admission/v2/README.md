# Tail-risk admission v2: completed support refinement, prospective planning only

V2 completed with command exit0,1.325858 CPU seconds and1.177953 wall seconds. It uses the completed three-REPAIR source audit and the already exposed, frozen v1 aggregate pilot moments. No worlds, Actor calls, PMFs, entropy or training were generated; no raw PMF was read. Original v1 files and the96 primary comparisons remain unchanged. Aquinas's independent v2 review is separate from this implementation receipt.

**This item allocated and launched no new samples. The user's standing authorization for continuing research remains in effect.** The frozen v1 field `future_samples_authorized_or_launched=false` describes that planner's execution boundary; it does not mean user authorization was missing.

## Numerical planning result

All counts below are even totals with half IID and half OOD. They are numerical planning scenarios holding the exposed pilot variances fixed, not achieved confidence or guaranteed power. Both grids were already declared in v1; v2 added no threshold selection or grid refinement.

| Effect scenario | V1 coarse N, h=1/256 | V2 coarse N | V1 fine N, h=1/1024 | V2 fine N | V2 fine per domain | Old15-label CPU reference, fine |
|---|---:|---:|---:|---:|---:|---:|
| Pilot effect |375,110|80,054|312,230|68,550|34,275|12.9437 h|
| Half effect |1,061,558|231,718|679,212|150,264|75,132|28.3730 h|
| Quarter effect |8,851,894|2,398,798|1,607,316|371,956|185,978|70.2332 h|

Full-effect fine-grid planning falls78.0450% from v1. Every one of the24 candidate/law/parent/cohort groups has a positive scenario margin for both grids. The fine grid also gives the smaller family total when the two already declared grids are combined on the same simultaneous event.

The full-effect bottleneck shifts to pooled, independent law, `teacher_occupancy_direct__budget_bias` versus `zero159`: risk N=68,550, mean N=24,694 and calls N=1,232. Its binding parent eta is1.169921875 and coordinate width35.32656250003638. At quarter effect the bottleneck is the OOD mean comparison for the same candidate/law/parent, requiring371,956 worlds. The full-family mean/calls-only totals under the unchanged98,376-coordinate multiplicity are63,384,148,952 and371,956; these are not the root's smaller-family mean/calls-only plan.

The historical cost reference is348.035247325 CPU seconds for512 worlds with15 labels. Linear extrapolation gives the displayed hours; future four-policy throughput, tail-coordinate streaming cost, cloud prices and wall time remain unmeasured. In particular,12.9437 h is not a measured future cloud budget or an authorization to launch an experiment.

## Source-derived ranges and unchanged statistical gate

| Cohort | Exact fee before rounding | Exact loss upper U, including2^-40 | U display | Paired mean width display |
|---|---|---|---:|---:|
| IID |75660473739824331/144115188075855872|219775661815811275/144115188075855872|1.5250000000009094|5.050000000001819|
| OOD |151320947479648665/144115188075855872|295436135555635609/144115188075855872|2.0500000000009093|6.1000000000018195|
| Pooled |Maximum domain bound|295436135555635609/144115188075855872|2.0500000000009093|6.1000000000018195|

All lower loss bounds remain-1. The audit proves repairs≤failures≤READs≤3 and at most six continuation actions. Its128 fixtures,9,646 abstract states and16,332 legal completion edges preserve actual charge words. V2 verified the five original function ASTs and linked the three audited source files to the frozen fresh2 source closure. The independent audit's0.494451449 CPU seconds are referenced as inherited evidence, not reexecuted or charged as new v2 work.

Risk-coordinate width is20((U-eta)_+ +(U-eta_c)_+), paired mean width2(U+1), and calls width12. V2 computed49,164 distinct widths with exact Fraction arithmetic and rounded each upward to binary64. The remaining parent duplicates reuse identical widths. The actual frozen thresholds produce no zero-width coordinates; the deterministic case is qualified synthetically. Both thresholds above U make the whole coordinate deterministic; the parent threshold alone does not.

The original grids still span[-1,3] and retain the conservative h penalty. Family size98,376, alpha1/20, log upper76/5,12 fixed candidate thresholds and all means/variances remain unchanged. Maurer–Pontil Theorem11 permits independent nonidentical observations, so fixed balanced pooled sampling remains covered by the design with the common maximum support bound. `DESIGN.md` supplies the derivation and primary-source location. J_lower is L_mean+L_risk/4+L_calls/100 on the same simultaneous event.

## Generic cap defect: visible and fixed in v2

Aquinas found that v1's doubling search could cross a non-power-of-two cap without testing its final allowed even values. The retained synthetic counterexample has margin7/10, variance0, width3 and log1: minimum even total12 is feasible under cap14, but the frozen v1 function returns `predeclared_search_cap`.

V2 clamps the doubling bracket to floor(cap/2), tests that endpoint and bisects only a known feasible bracket. Cap14 and odd cap13 now return12; cap11 correctly returns infeasible.324 exact finite cap cases,50 exact support endpoint cases and450 rational mixture cases passed. The existing10 v1 exact pilot-moment checks are reused by hash; no PMFs were reread. All144 v1 plans were rechecked from their original aggregate moments using cap2^40: every risk, mean, calls and joint count is unchanged. V1's source and failure/counterexample evidence remain sealed.

## Reproduction and execution receipts

Python3 and NumPy are required. Run from this v2 directory. Set the four task-specific paths to the existing frozen evidence and source directories; the runner creates a fresh output directory only inside v2. Do not rerun the scientific evaluator or the source-control audit.

```bash
python -B plan.py \
  --v1 "$TAIL_V1_ROOT" \
  --support-audit "$TAIL_SUPPORT_AUDIT_ROOT" \
  --source-closure "$TAIL_SOURCE_CLOSURE_ROOT" \
  --fresh-source "$TAIL_FRESH_SOURCE_ROOT" \
  --output run2
```

The completed run used the same command and flags with `--output run1`: exit0. The four source/protocol/design files were saved in `run1/SOURCE_FREEZE.json` and `run1/SOURCE_SNAPSHOT.json.gz` before aggregate-moment access. `ATTEMPTS.public.jsonl` preserves every v2 run; there was one successful planning attempt and no failed runner attempt. The v1 helper's concrete failure remains recorded in the synthetic test result, not silently removed.

Packaging verification command: `python -B seal.py`. This verifies source freezes, the v1 seal, receipt arithmetic and public sanitization; it does not rerun planning. It creates `STATUS.public.json`, `COST_LEDGER.public.json`, `PUBLICATION_ALLOWLIST.json` and `V2_SEAL.public.json` without overwriting existing receipts. Exact full cost totals are in that ledger, including0.058568 CPU seconds of precheck,1.325858 of v2 qualification, the final static check and the inherited7.217974 measured CPU seconds of v1 plus its seal. Interactive source inspection and editing overhead were not benchmarked; the separately executed support audit is identified without double-counting it as this worker's execution.

## Public allowlist and pins

`run1/ALLOWLIST.public.json` binds only the following two unchanged candidates to the two unchanged parents `e6` and `zero159`, across both laws and all three cohorts. It grants no production or parameter admission.

| Candidate | Bytes | SHA256 |
|---|---:|---|
| teacher_occupancy_direct__budget_bias |1272|cb3a6044e66ebe014aae7c3714bf1991d392c84a815dba68c7dcd19e01694d57|
| teacher_occupancy_adam__budget_bias |1272|0020bf0da32de09d2fb4960dd169c97fffcf56d108b6721213895485299e025e|

| Receipt | SHA256 |
|---|---|
| run1/RESULT.public.json |8356d39685061e7aaa1ad63d879ce954c954d22a4bf9b13f5472094fd76230e2|
| run1/SOURCE_FREEZE.json |dc5ca4848b4c4be93069d774bcfcaf592ce22530be8ec24220c02068dc75356a|
| run1/ALLOWLIST.public.json |fdd6d50a0a4fee02e8d5bd112f5b9a9ccc4f2d8d95f95cb6298b63e35c717a1f|
| Source support audit result |610c8c0d5359310df587c8ee092dff82b692003f3dca38bfc349ae6fafe4ac97|
| Preserved v1 seal |13c9fc595c0ee11234faf89a48ee7a84ba6e8bdea8ec27a6fd9f604213e67472|

`PUBLICATION_ALLOWLIST.json` gives the exact file-level publication list and pins. It permits source, input identities, aggregate ranges and planning receipts only: no raw PMFs, per-world records, argv, temporary input paths or private artifacts. `V2_SEAL.public.json` binds that inventory and the final status/cost receipts. No Git, Library, cloud runtime, deployment or live owner state was changed.
