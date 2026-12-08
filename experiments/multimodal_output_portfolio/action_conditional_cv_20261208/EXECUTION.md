# Reproducing the independent action-CV study

No new action-CV neural qualification or formal run has executed. These commands describe the reviewed entry points. They are not authorization to replay an existing canonical scientific attempt. The runtime owner performs all dispatch and records launch, observation, collection and independent retention.

## Files and prerequisites

Use Python with `-B` throughout so sealed source directories do not acquire pycache. CPU Torch, NumPy and Pillow are required. The model uses float64; the registered global default remains float32. Threads and interop threads are one, with deterministic algorithms enabled. The full observed environment must match the complete numeric qualifier and then the new neural qualifier. No specific old Colab version is automatically accepted.

The source root is `source_v1/`. Set `PYTHONPATH` to this root when invoking the action module. The source manifest contains all 135 declared files; the manifest itself is the 136th file. Keep manifests and inherited directory structure intact.

Inputs are separately pinned:

- Complete historical 44-model registry `1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8`.
- Exactly the twelve original packets listed by `MODELS12_INPUT.json`, colocated with that registry under their original basenames. The other 32 packet files are not needed for this study's initial import or wiring qualification.
- Original `CHECKPOINTS.json` and public-source provenance. Formal initial tensors come from the four original initial packets, not a cross-version random head reconstruction.
- Frozen external numeric source 2b2be, its original exception trace, high-precision reference and kernel protocol.

Do not put output inside any sealed source directory. Use fresh, explicitly assigned output directories. Recovery files provide complete checkpoints for inspection/export, but the CLI does not implement automatic continuation of an interrupted run.

## 1. Qualify the actual numerical runtime

In a separate process with the unchanged numeric source root on `PYTHONPATH`:

```bash
python -B -m experiments.multimodal_output_portfolio.joint_hepta_20261029.qualify_logmass_kernel_v1 \
  --source-manifest "$NUMERIC_SOURCE/LOGMASS_SOURCE_MANIFEST.json" \
  --source-sha256 2b2be7278596974e8090f06f597634310d0b5b230c1476bb687127aca56a5b0a \
  --inputs "$NUMERIC_INPUTS" \
  --protocol "$NUMERIC_PROTOCOL" \
  --output "$NUMERIC_OUTPUT"
```

The source, input and protocol pins are listed in `NUMERIC_GATE_INTERFACE.json`. The whole 89/114 population must succeed. Preserve every forward/gradient witness and rejection. Verify the full output archive independently before admitting neural work. Record the actual `RESULTS.json` SHA as `NUMERIC_RESULT_SHA`; the former f97 result is historical provenance only.

## 2. Run the complete new 64-request qualification

Set `PYTHONPATH` to the new action source root, not the numeric source root. `ACTION_SOURCE_SHA` comes from `SEALED_SOURCE_V1.json`, once sealed.

```bash
python -B -m experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_action_cv_entry_v1 qualify \
  --source-manifest "$ACTION_SOURCE/ACTION_CV_SOURCE_MANIFEST.json" \
  --source-sha256 "$ACTION_SOURCE_SHA" \
  --numeric-qualification "$NUMERIC_OUTPUT/RESULTS.json" \
  --numeric-qualification-sha256 "$NUMERIC_RESULT_SHA" \
  --historical-registry "$PACKETS12/MODEL_REGISTRY.json" \
  --checkpoint-manifest "$INPUTS/CHECKPOINTS.json" \
  --output "$QUALIFICATION_OUTPUT"
```

This performs all eleven component checks, 24 paired replay/probe requests and 40 actual training requests. It does not select a smaller population when inputs, capacity or execution fail. Complete success requires all eight actual updates and four strict checkpoint restorations. Preserve complete failure receipts, optimizer started/returned counts and all partial checkpoints. Independent full archive verification remains required even if `QUALIFIED.json` exists.

Record the exact new `QUALIFIED.json` SHA as `NEURAL_QUALIFICATION_SHA`. Every later entry requires the same numeric input and new neural qualification:

```bash
--numeric-qualification "$NUMERIC_OUTPUT/RESULTS.json" \
--numeric-qualification-sha256 "$NUMERIC_RESULT_SHA" \
--qualification "$QUALIFICATION_OUTPUT/QUALIFIED.json" \
--qualification-sha256 "$NEURAL_QUALIFICATION_SHA"
```

## 3. Run complete registered endpoints

Use operation `train`, the same source/numeric/neural arguments, the historical registry and checkpoint manifest. Supply one or more exact `--run-id` entries from `sampled_action_cv_plan_v1.all_runs()`. Omitting run IDs declares all sixteen; it is not appropriate when a dispatcher has assigned a smaller complete-run shard.

Every assigned run completes all 32 updates and 160 actual requests. The implementation does not silently shorten runs to a provider wall-time limit. A new provider needs an appropriate reviewed dispatch boundary; it must not disguise a partial run as a final endpoint. Model exports occur at 0, 8, 16, 24 and 32 updates, and a latest complete recovery tensor is retained after every committed update. Superseded recovery tensors created by this run may be replaced; exported tensors and small receipts remain.

Use operation `collection --role TRAIN` with every assigned shard root, preserving frozen run order in the declaration. This command declares pins; it does not itself certify success. Operation `registry` consumes that collection and all its exact source/qualification/input pins. It independently reads all original run/update/row/optimizer/checkpoint records, restores full state, and rejects any incomplete or failed endpoint. Only the complete sixteen endpoints produce the new twenty-model registry. Export performs no model execution or optimizer update.

## 4. Fresh SELECTION and TEST

Operation `evaluate --role SELECTION` takes the new registry path/SHA, complete qualification, source and numeric arguments, plus an explicitly assigned contiguous `--start` and `--stop` range of `evaluation_cases("SELECTION", models)`. The full population is 15,680. Range order and identities come from the plan; outcomes never choose a range or replacement seed.

Declare all successful and failed shard roots using operation `collection --role SELECTION`, then run operation `analyze --role SELECTION --collection ... --collection-sha256 ...`. The strict collector checks the whole exact population, original media, core traces and fee ledgers. It writes full collected rows and `SELECTION.json`, retaining failure denominators. The complete selection must freeze all 100 model-budget choices before any TEST dispatch.

Operation `evaluate --role TEST` additionally requires the exact frozen `--selection` and `--selection-sha256`. Its full population is 25,600. Use the frozen plan's actual cases and partition boundaries; do not reconstruct or substitute choices in transport code. Complete TEST collection and analysis use the same selection pin. Analysis performs the 2,000 declared shared source bootstrap resamples and retains every model/arm/replicate, including failures and negative results.

The analysis/collection commands require the new neural qualification and numeric result too. Their scientific request count is zero. Their requirement to use the registered environment is an implementation contract, not a claim that bootstrap arithmetic executes a neural model.

## Scope of actual evidence

The current repository contains source, protocol, input identities, real formatting receipts and pure contract-test receipts. It contains no new action-CV training advantage, TEST result or completed 64-request qualification. Those statements must only be updated with exact actual result, runtime and archive pins after dispatch completes.
