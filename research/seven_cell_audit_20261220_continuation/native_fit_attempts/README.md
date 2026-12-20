# Native LEARN fitting-attempt replay

This is a bounded Python owner integration fixture. It uses the previously fixed HIA forward and wide-LS libraries and the real existing `ToolCell`, `CellOwner`, `PopulationSessions`, and independent qualification callback. PRED executes native dynamics and LEARN executes fixed native LS; the other five roles remain numerical dot-product placeholders. It adds no registry kind, changes no old frozen source, and does not establish optimizer learning or RSI.

## Publication and execution order

Publish all new sources and the protocol, then copy the exact closure in `fixture_artifacts.files()` to an independent source tree. The external source manifest contains `schema`, `publication_commit`, and `files` (a list of `path`, `bytes`, and `sha256`). Root must independently pin it before warm execution. No new source module needs to be imported while producing this manifest; enumerate the listed directories and files directly.

The closure consists of all `scripts/hepta_cells/*.py`, `scripts/hepta_pred1/*.py`, this directory's six Python files and three documents, the unchanged `native_parameter_owner/loop_data.py` and `loop_process.py`, and `hia_temporal_identification_native/native_runtime.py`. The two new fitting modules are included in `hepta_cells`. No cached bytecode is allowed in the frozen tree.

The paths below are the planned workspace paths; pins are supplied by root after publication, never guessed. The output directory must be new. Each command is a separate real process.

```bash
python3 -B /workspace/scratch/1d6dbe589671/continuation_20261220/native_fit_attempts/frozen-v1/source/research/seven_cell_audit_20261220_continuation/native_fit_attempts/run_fixture.py warm \
  --output /workspace/scratch/1d6dbe589671/continuation_20261220/native_fit_attempts/result-v1 \
  --manifest /workspace/scratch/1d6dbe589671/continuation_20261220/native_fit_attempts/frozen-v1/SOURCE_MANIFEST.json \
  --source-pin ROOT_SUPPLIED_SOURCE_SHA256 \
  --forward-library /workspace/scratch/1d6dbe589671/continuation_20261220/hia_temporal/build-v1/libtemporal_be_q24.so \
  --estimator-build /workspace/scratch/1d6dbe589671/continuation_20261220/hia_temporal_identification_native/build-v1
```

After successful warm execution, root independently checks and pins `WARM_INDEX.json`. Then:

```bash
python3 -B /workspace/scratch/1d6dbe589671/continuation_20261220/native_fit_attempts/frozen-v1/source/research/seven_cell_audit_20261220_continuation/native_fit_attempts/run_fixture.py cold \
  --output /workspace/scratch/1d6dbe589671/continuation_20261220/native_fit_attempts/result-v1 \
  --manifest /workspace/scratch/1d6dbe589671/continuation_20261220/native_fit_attempts/frozen-v1/SOURCE_MANIFEST.json \
  --source-pin ROOT_SUPPLIED_SOURCE_SHA256 \
  --warm-pin ROOT_SUPPLIED_WARM_INDEX_SHA256
```

`*_ATTEMPT.json` is written before execution; `*_PROCESS.json` retains success/failure, full Linux kernel lifetime identity, source/library checks and whole-process wall/CPU timing. Warm/cold cost files retain actual native calls and native timing separately. Native trace includes original raw inputs, outputs and canaries. Immutable database snapshots accompany each case; live databases remain separate because cold readback appends a genuine attempt record.

## Fixed acceptance scope

Warm must complete all three predeclared cases: NoUpdate with a real native reply and lost acknowledgement recovered through the original owner; a candidate independently evaluated and actually rejected by owner admission; and an unknown before-port connection failure whose pending request is never retried natively. Both completed cases then commit one extra external observation and fit exactly once under a different key. Each of the four completed jobs has two complete warm receipt replays; cold replays all four and preserves the unknown case. Known-job replay also checks all retained tables and budget are unchanged.

Expected warm cost is 226 native BE calls, four native LS calls, 258 validated input rows, 194 wide fold rows and 210 target computations. The zero-information 64-row call returns after validation and before the wide fold. Expected cold native/target cost is zero; host validation and readback still cost CPU/time and are retained. Full source/unused manifests and exact method/library/ABI identity determine reuse. A fitting result supplies no qualification. HOLD evaluation occurs inside the warm process with separate heldout data and an exact qualification mapping; it is a functional rejection control, not another externally sealed research EVAL phase.

If a phase fails, preserve its entire directory. Do not rerun it in place, recompute an unknown job, loosen a gate or fabricate missing elapsed cost. A hard crash may leave a known reply pending when the original complete invocation elapsed is unavailable; native kernel timing is not a substitute.
