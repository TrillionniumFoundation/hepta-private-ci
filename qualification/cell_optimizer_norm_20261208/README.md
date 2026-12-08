# Finite gradient normalization before Adam

This patch closes four reproduced numerical failures in the actual `Model.fit_step` path inherited by the diagonal SSM, GRU and research CfC kernels. It builds on integration commit `3ade4c445f1994baae54ef4988320e32a5e3a98a` (#8216). It does not establish task improvement, deploy a model, or qualify RSI.

## Problem and change

The old implementation squares raw gradients before clipping. A finite `1e200` component therefore produces an infinite computed norm and is rejected, although its clipped value is finite. Conversely, a representable gradient near `exp(-400)` is incorrectly classified as zero when its square underflows. Forming `clip/norm` can also underflow even when the desired clipped coordinate is representable. Finally, the fixed `1e-12` norm floor changes the requested clipping rule for small nonzero gradients.

For finite gradients, let `M = max(abs(g))`. The original gradients are truly all zero exactly when `M == 0`; that case keeps the existing no-update behavior, including nonzero old Adam moments. Otherwise compute `s = sqrt(sum((g/M)^2))`. In real arithmetic `1 <= s <= sqrt(P)`. Compare `M > clip/s` without forming `M*s`. If clipping is necessary, form each clipped coordinate as `(g/M)*(clip/s)`. The original Adam moment, bias correction and parameter-update implementation follows unchanged.

This avoids the four demonstrated norm failures. Floating point rounding remains, small relative coordinates may still underflow, and arbitrary finite learning rates or clipping caps can overflow later Adam arithmetic. This patch does not claim a complete finite-input guarantee. The existing higher-level temporal candidate path already checks final parameter and moment arrays before publishing its isolated candidate.

Active changes are limited to `scripts/hepta_pred1/models.py`, five regression methods in `scripts/hepta_cells/test_optimizer_numerics.py`, and the existing architecture workflow's Python dependency gate. That gate now includes the new module and requires 26 observed methods, up from 21; no threshold is relaxed.

## Frozen cases and actual outcomes

The same new tests execute the original and candidate code, with no replacement loss or gradient producer. Each method covers all three actual kernels.

| Case | Independent observable | Old source | Candidate |
| --- | --- | --- | --- |
| Logits `[400, 0]`, allowed class 0 | Signed first moments `0.1*exp(-400)` survive; step advances | Three failures: falsely treated as zero | All three pass |
| Finite action `1e200`, cap 5 | Dominant actual head gradient `-1e200`; independent `math.hypot(m/0.1)` equals 5 | Three `FloatingPointError`s before update | All three pass |
| Action `1e100`, cap `1e-250` | Dominant clipped component and first moment remain nonzero | Three failures: scale underflows to zero | All three pass |
| Gap `log(1e20)`, cap `1e-21` | Clipped norm equals the declared cap without a fixed floor | Three failures: achieved norm about `1.4142e-29` | All three pass |
| All labels allowed after actual warmup | Zero loss; parameters, moments and step unchanged bit for bit | All three pass | All three pass |

The `1e200` action is accepted by the direct Model API. It exceeds the separate CellOwner JSON bound of `1e100`; the test does not claim it was admitted through that owner. CfC remains a research kernel, not a newly registered production lineage.

### First Colab campaign: preserve the failed full gate

PLAN SHA256: `7df5ccf8979476b5b3a76ca2565a8509c060271f67e662346fadbb13b9bdce91`.

The baseline ran five methods, with nine failing subtests and three error subtests. These match the predeclared negative controls. The existing CI parser subtracts subtest failures from method counts and records zero passed methods; that does not mean the three unknown-label controls failed. Full unittest logs and raw arrays are retained.

The candidate ran 26 methods: 25 passed, and one existing dependency-integration method failed to import `hepta_cells.temporal_qualification`. All 15 new kernel/case scenarios passed. The file already exists in the repository; this was an omitted dependency in the isolated cloud bundle. The original `all_checks_passed=false` report remains unchanged.

### Scoped Colab repair: only the unexecuted existing method

PLAN SHA256: `bc462bcfc22c0ea099801d18c8e20c64a310bab78f3c26fa823c47909522dd0f`.

The repair adds the exact upstream dependency, SHA256 `115ba149da918731bc16f43e2c09c5392334af0964b62ae742531f62854ea7df`, without changing the model, tests, seed, acceptance tolerances or numerical thresholds. It runs only `DependencyIntegrationTests.test_temporal_gradients_and_optimizer_restore`, which passes across the three kernels. The other 25 passing methods and old negative-control campaign are not rerun.

The combined retained runs therefore establish passing observations for 26 unique methods. They are **not one all-green 26-method execution** and are not hosted GitHub CI. The Git commits inside the science archives identify isolated clean Git mechanics fixtures, not the published repository head.

## Actual work and cost

There were two unique Colab CPU campaigns, one initial run and the explicitly scoped missing-dependency repair, with automatic retries disabled. Each source manifest was checked before model imports. Python was 3.13.18, NumPy 2.4.6, with one numerical thread and no scientific dependency installation. Both provider requests reached `COLLECTED` and released their leases.

| Retained phase | Recurrent fit attempts | Non-None returns | Actual recurrent Adam steps |
| --- | ---: | ---: | ---: |
| Original-code negative controls | 18 | 15 | 9 |
| Candidate 26-method gate, including retained import failure | 432 | 432 | 428 |
| One-method dependency repair | 18 | 18 | 18 |
| Total | 468 | 465 | 455 |

These are observed Model/CfC optimizer counters, not a claim that every other project's training operation is zero. Complete project call profiles, including semantic-cell functions, remain in each `worker.json`. Across these phases the actual recurrent counters are 592 constructions, 1,135 forwards, 3,985 recurrent steps, 1,145 head calls and 827 coarsened-loss / backward calls. None is a new external encoder request or an independent task-family evaluation; `N=0`.

The initial science wrapper took 8.745656051 s, within its 8.872833216 s bootstrap. The repair wrapper took 1.507529500 s, within its 1.579707200 s bootstrap. Nested timings must not be summed as independent cost. Source preparation, provider control, transfer, format environment repair and publication have separate records; these short science timings do not purport to be the full audit's wall cost.

The root review independently hashes all initial input/output manifest files and reads every one of the 36 captured before/after states from the new regression campaign. It reconstructs clipping using `math.hypot` and closed-form moments, checks exact no-update cases, and imports no Model or test module. The repair archive is independently checked against its input/output manifests as well.

## Formatting and source identity

The original `just fmt --base <fixture>` and `just fmt --base <fixture> --check` both completed successfully using Ruff 0.15.13, the exact version and wheel SHA from the unchanged upstream lockfile. The active model is byte-identical to the as-run candidate:

`bbf3ead13ed5eb96cafa64be1a71bf253881ab4497d7133417f5fc4bb4b33a2b`.

The new test changes only layout under Ruff; independent Python AST comparison is equal. Its as-run SHA is `eceadf14a9185196be4b9f66030f32495d90e9d1b1e0ef643d531f33c575e303`, and formatted SHA is `908bea826cba56f135808511d6d7898d2fe67a92186c51541e3c6a1d9d7fcb9e`. No behavior or model experiment was repeated after formatting. All 13 upstream sealed Rust evidence files were checked by the unchanged formatter policy.

Earlier tooling failures are retained: missing uv; a 150 s pip installation timeout; a 240 s supervisor timeout after the uv download and a partial Ruff download; and a local-wheel provenance mismatch before Ruff execution. The exact immutable Ruff download was resumed with a validated HTTP byte range, then checked against the complete lockfile SHA. Installing the named locked requirement from the verified local wheel resolved the provenance mismatch. No formatter recipe, lockfile, manifest or exemption was altered. The pip timeout's captured partial stdout/stderr buffer was lost before serialization; only its exception and command metadata survive. This limitation is explicit rather than reconstructed.

## Evidence index

`PLAN-v1.json`, `PLAN-repair-v2.json`, `UPSTREAM_INPUTS.json` and the as-run manifests fix the source and budgets. `COST.json` contains observed counters and nested times. `RESULT-v1.json` preserves the failed full gate; `RESULT-repair-v2.json` preserves the scoped pass. `ROOT_RAW_ARRAY_REVIEW.json` and `ROOT_REPAIR_REVIEW.json` record independent readback. `CONTROL.json` binds the unique request IDs and terminal provider receipts.

| Immutable archive | Bytes | SHA256 |
| --- | ---: | --- |
| `cloud-evidence-v1.tar.gz` | 273091 | `d8adc5c6150492958e1b810a4d268d3cc92bd59044233cb98bf4db6bcfce719f` |
| `cloud-evidence-repair-v2.tar.gz` | 124957 | `7b3bd04354e1d0d5fa251f5c7f8eb34389ed875e353b45a5046fd0e00156c66d` |
| `format-evidence.tar.gz` | 102520 | `78bf846cd21b83752e58a5a5a0ca4cc55c317d2b8bb57393492d1e3d4032673d` |

All archives contain original source or logs, including failed outcomes. No new large-blob exemption is required. They support a bounded numerical correctness repair and reproducible engineering evidence, not general floating point safety, predictive usefulness, cell differentiation sufficiency, live adoption, or recursive self-improvement.
