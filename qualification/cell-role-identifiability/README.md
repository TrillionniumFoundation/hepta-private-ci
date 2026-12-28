# Seven-role owner closure: independent replay and readout lesion

This directory preserves work already executed during the 2026-12-14 audit. Packaging did **not** run a new experiment, retrain a model, or generate a new evaluation set. The source is fixed at **`b98332e42a15986c576b7adbdaf6bd53a10c4d65`**. The accompanying audit of main is separately pinned at `7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6`.

Two observations are new relative to the earlier `f46cd6015255cde27bed9e180dd14b46dc6f1b09` audit: the entire latest 25-test numerical/dependency suite was actually rerun, and the existing owner-closure candidates underwent a retrospective branch-output lesion. The seven-role lifecycle implementation, sign-cue task, and earlier research findings were already present; they are not claimed as new code or discoveries here.

## Actual results

The exact existing test command completed **25/25 tests, 6.299 seconds, exit 0**: 6 PRED model tests, 4 dependency/integration tests, 7 semantic numerical tests, and 8 temporal numerical tests. The verbatim log is `cells_numerics_tests.log`. This fills the previous audit's narrow gap that the final numerical fixes had not been followed by a complete 25-test replay. It does not establish native integration, cloud qualification, general intelligence, or RSI.

A separate retained run of the unchanged `population_closure.py` completed the finite Python/SQLite train–evaluate–adopt–resume chain. Its report records 3.105409901 seconds of wall time, 0.485600459 parent CPU seconds, and 0.57 child CPU seconds. These are local execution measurements, not total system costs. It consumed 24 original observations, executed 2 LEARN calls and 1 ACT call, and replayed 3 receipts without additional tool invocations. External effects were zero.

The lesion uses the **original six evaluation cues** `[-0.9,-0.6,-0.3,0.3,0.6,0.9]`, the same fixed candidate checkpoints, and the original rule `action = int(MEM margin + PRED margin > 0)`. It zeroes selected readout branches without updating a weight or changing the original protocol.

| Readout intervention | Correct / total | Decisions changed from full | Mean NLL |
|---|---:|---:|---:|
| Full MEM + PRED | 6/6 | 0 | 0.00007566185991748831 |
| MEM output zeroed; PRED retained | 6/6 | 0 | 0.0002753657476533225 |
| PRED output zeroed; MEM retained | 6/6 | 0 | 0.1640689840064376 |
| Both outputs zeroed | 3/6 | 3 | 0.6931471805599453 |

**Accuracy on this fixture does not identify either branch as necessary.** Both branches learned the same cue-sign target. On these six points their margins have the correct common sign, so any nonnegative weighting with at least one positive coefficient preserves the same decision. The summed logits reduce NLL, but that alone does not establish independent information, calibration, functional specialization, or a benefit per unit of computation. PRED's training and evaluation actions are all zero, so the fixture also does not test useful action-conditioned forecasting.

This is a **retrospective, single-configuration, single-seed diagnostic**, not a new holdout or six independent training replications. Only MEM/PRED readouts were ablated. No training, time, energy, or memory savings were measured by the intervention. It does not show that either role is unnecessary on other tasks, and the already inspected cues cannot subsequently serve as an untouched confirmatory panel. It grants no adoption authority and makes no RSI claim.

## Seven-role progress at the pinned source

The actual lineages are **PERC, MEM, PRED, CTRL, VERIFY, ACT, LEARN**, declared in `scripts/hepta_cells/population.py`. They are distinct from main's 11 execution-role descriptors and HNMF's seven memory populations. The plan retains seven responsibilities, permits 7–128 logical instances, and defaults to two plastic cells with a configurable cap of three. The admitted family descriptions do not imply that all seven roles have trained models.

| Role | What the retained closure really executes | Remaining capability boundary |
|---|---|---|
| PERC | Two-dimensional identity feature provider and a fixed 2×2 head plus two biases: 6 fixed parameters | No raw-text/image/audio encoder learning in this run |
| MEM | Private 6-parameter semantic head, 8 training cues, 64 SGD steps; NLL 0.6931471805599453 → 0.1640689840064376 | Same-task symbolic association, not demonstrated long-term factual memory or retrieval superiority |
| PRED | GRU with input 2/action 1/output 2/hidden 4, seed 41: 118 parameters; 8 two-step episodes, 64 updates; NLL 0.7633060857223191 → 0.0002753657476533225 | Actions are constant zero; useful action conditioning and new task families remain untested |
| CTRL | Frozen dot product summing MEM/PRED class margins | No learned controller or demonstrated information-value, risk, or compute allocation |
| VERIFY | Finite rules for binary action and operation-binding fields | Actual rule execution, but not a calibrated general critic or independent EVAL authority |
| ACT | Host-owned ToolCell and SQLite action ledger, with receipt replay | No external environment effect or learned temporal skill in this run |
| LEARN | Host-owned workflow invoking real MEM/PRED candidate producers; lost-ACK readback avoids duplicate training | A bounded update workflow, not demonstrated multi-generation improvement of the improver |

The owner checks current versions, unused observations, stale runs, replay/readback, and adoption identity. Sequential per-cell adoption does not demonstrate joint atomic adoption or joint terminal utility; a same-host evaluator process does not establish independent credentials; an injected lost ACK does not establish arbitrary process-kill recovery. `notes_cells.md` retains the fuller independently reviewed source/caller matrix, main-versus-research distinction, and next-step proposals. Those proposals are not implemented capabilities.

## Evidence inventory and identity

| File | Contents |
|---|---|
| `diagnose_readout.py` | Original diagnostic script, unchanged |
| `readout_lesion.json` | Original results, per-cue logits/actions/NLL, model identities, all 51 Python source hashes, and checkpoint immutability check |
| `cells_numerics_tests.log` | Exact completed 25-test replay log |
| `EXECUTION_MANIFEST.json` | Original source/execution inventory with exact source pin, Python/Numpy versions, 51 source hashes, and 27 original artifact hashes |
| `closure_evidence.tar.gz` | Only the 23 originally manifested closure files: checkpoints, source observations, training/evaluation/adoption/resume receipts, protocol, report, and the two SQLite ledgers |
| `notes_cells.md` | Original independent audit notes, unchanged; 186 lines |
| `PACKAGE_MANIFEST.json` | Current package hashes, original-path mapping, archive member hashes and sizes, and bounded artifact/privacy review |

The original execution manifest uses scratch-relative paths. `PACKAGE_MANIFEST.json` maps the copied files and archived members to those original paths; it does not rewrite historical evidence. The 51 source files are **not duplicated**: recover them from the pinned Git commit and check their retained hashes. Every archived member preserves its original bytes. Only gzip/tar container metadata is normalized. Temporary SQLite inspection sidecars are excluded because they were not part of the original execution manifest.

Both SQLite ledgers contain the synthetic `principal:closure` / `agent:closure` scope. The packaging review checked all retained closure bytes, uncompressed NPZ members, database integrity, and 915 SQLite text cells; no credential-pattern matches were found. Database rows are local fixture state and numeric training/tool receipts, with no provider credentials or external-account data. The review is bounded evidence inspection, not a claim of universal secret detection.

## Reproduction

From a repository containing the fixed Git object, prepare an isolated source directory and unpack the retained evidence. Replace these absolute destination paths with new directories:

```sh
CELL_ROLE_SOURCE=/absolute/path/cell-role-source
CELL_ROLE_EVIDENCE=/absolute/path/cell-role-evidence
mkdir -p "$CELL_ROLE_SOURCE" "$CELL_ROLE_EVIDENCE"
git archive b98332e42a15986c576b7adbdaf6bd53a10c4d65 scripts/hepta_cells scripts/hepta_pred1 | tar -x -C "$CELL_ROLE_SOURCE"
tar -xzf qualification/cell-role-identifiability/closure_evidence.tar.gz -C "$CELL_ROLE_EVIDENCE"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B qualification/cell-role-identifiability/diagnose_readout.py \
  --source-root "$CELL_ROLE_SOURCE" --closure "$CELL_ROLE_EVIDENCE/closure" \
  --output "$CELL_ROLE_EVIDENCE/reproduced-readout-lesion.json"
```

The diagnostic opens its output exclusively and refuses to overwrite an existing result. Its saved-source and checkpoint hashes must agree with this package before interpreting the reproduced numerical results. Runtime-library differences should be recorded rather than silently changing the source pin.

The exact numerical test replay can be repeated from the extracted source directory:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=scripts python -B -m unittest \
  hepta_pred1.test_models hepta_cells.test_dependency_integration \
  hepta_cells.test_semantic_numerics hepta_cells.test_temporal_numerics -v
```

To independently rerun the original owner closure, use `PYTHONPATH=scripts python -B -m hepta_cells.population_closure --output /absolute/path/new-closure` from that source directory, with one-thread BLAS settings as above. A fresh execution has new process IDs, timings, and ledger bytes; those are not expected to reproduce the historical receipts byte for byte. The archive here is the actual already-completed execution, not regenerated evidence.
