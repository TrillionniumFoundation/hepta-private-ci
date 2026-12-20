# Fixed exogenous-probe witness

This source package prepares one finite functional witness for the already built IV-W kernel. Source publication, an external manifest pin, and root release precede every constructed row and native call. It does not execute a new learning-quality study.

## Source closure

| File | Responsibility |
|---|---|
| `balanced_probe.py` | Construct the fixed six-sign factorial only when explicitly called; pack common observations and two instrument choices. |
| `fraction_check.py` | Independent physical-unit Fraction moment equations and complete 240-byte encoding. |
| `probe_check.py` | Check each actual returned call, its raw buffers/guards, the Fraction output and the analytic constants. |
| `run.py` | Full source gates, retained observations, exactly two native calls, failure-prefix accounting and final source/input checks. |
| `protocol.json` | Fixed cases, causal construction, deployed native identities and expected work. |
| `MATH_PROPOSAL_ZH.md` | Identifiability derivation, feedback counterexample and exact finite constants. |
| `CONTRACT_ZH.md` | Evidence, execution, statistical limits and accounting contract. |
| `README.md` | Source/CLI/artifact map. |

The root creates an external `SOURCE_MANIFEST.json` with schema `hepta.exogenous-probe.source.v1`, the real `publication_commit`, and a `files` object mapping precisely these eight basenames to `{bytes, sha256}`. This manifest is not a self-certified source substitute: the CLI receives its SHA256 from the root.

The runner also requires the unchanged eight-file migration capsule and fourteen-file native capsule specified in `protocol.json`. Only the migration IO/source helpers and the qualified native transport execute; old data loaders and old study or migration runners do not. No new compiler build is requested.

## Released invocation

```text
python3 -B /FROZEN_PROBE/source/run.py \
  --manifest /FROZEN_PROBE/SOURCE_MANIFEST.json \
  --source-pin EXTERNAL_PROBE_MANIFEST_SHA256 \
  --transport-manifest /MIGRATION/source-v1/SOURCE_MANIFEST.json \
  --transport-source-root /MIGRATION/source-v1/source \
  --native-manifest /IV_NATIVE/source-v1/SOURCE_MANIFEST.json \
  --native-source-root /IV_NATIVE/source-v1/source \
  --build /IV_NATIVE/build-v1 \
  --qualification-root /IV_NATIVE/qualification-v1 \
  --output /NEW_PROBE_RESULT
```

This command is a post-publication interface, not authorization to execute the unpublished source. Each path refers to an immutable pinned input except the fresh output directory. The outer launcher records actual argv, UTC, exit code, stdout/stderr and process cost, and binds the resulting files after exit.

## Result artifacts

`LAUNCH.json` precedes source loading. `INPUTS/` and `INPUT_MANIFEST.json` retain consumed source/build/qualification inputs and their final rechecks. `IMPORTED_ORIGINS_BEFORE.json` and `IMPORTED_ORIGINS_AFTER.json` record actual project modules. `OBSERVATIONS.jsonl` retains every constructed row before its relation check; `INPUT_FRAMES.json` binds the two frames to that saved observation sequence.

`CASE_INTENTS.jsonl` records each planned actual call. `NATIVE_TRACE.jsonl` retains all before/after source, output, workspace and canary bytes. `CASE_RESULTS.jsonl` retains post-return exact comparisons; failures additionally retain `CASE_FAILURES.jsonl`, including the completed native/host prefix. `RESULT.json` records the final outcome only after input/source checks and includes an index of all prior result files. A missing completion remains unknown and is never an automatic retry signal.

The intended result is two different candidate parameter pairs on identical observations: actual-U instruments `[352,640]`, independent-probe instruments `[256,512]`. The second pair matches this construction's exact teacher. These are prescribed algebraic witnesses, not held-out task scores; no aggregate quality gain, adaptation benefit or RSI claim follows.
