# Memory feature expansion: fixed control and execution protocol V1

Status: registered before any new feature-expansion build or control. The complete numerical derivation is DERIVATION_V2.md. CONTROLS_V1.json fixes the twelve original test names and expected nested method calls; SOURCE_FREEZE.json binds their complete source bytes. Nothing in this protocol represents an executed result.

## Numerical and lifecycle boundary

The API appends bounded signed Q12 first-layer columns and exact zero head rows, separately to the fixed anchor and actual active model. Existing hidden rows remain in order and the bias row moves to the last coordinate. The old cross-width head-edit API is unchanged. Migration re-evaluates every retained active original observation, including zero-weight rows, under the new epoch; it never resurrects removed identities.

The full old S/B/c block must remain exactly equal under the bias permutation. Imported history is carried forward and participates in the transition request digest. Source state is borrowed and remains unchanged on success or refusal. A numerical generation field does not authenticate a serving owner. Source revalidation, serving adoption, feature novelty and useful-work flags remain false.

The implementation currently rebuilds full statistics and uses the existing full Cholesky solver. This is not a cached Schur/RLS performance implementation. An initial zero functional change does not remove the extra first-layer inference cost.

## Fixed controls

| ID | Main observation |
| --- | --- |
| F01 | Eight fixed integer inputs verify zero-head embedding, signed rounding, row stride and preserved raw logits/bits; old cross-width head_edit_bound still refuses. |
| F02 | A complementary identity feature changes actual predictions through the unchanged original ridge solver, integer quantizer and zero-input hard guard. |
| F03 | Duplicated features lower the anchored objective by sharing regularization, while the resulting function already exists in the old span; rounded output is not the integer optimum. |
| F04 | The fixed anchor and actual active artifact are padded separately, preserving the full original-coordinate objective and exact source state. |
| F05 | Disjoint expanded shards merge to the same statistics; old import history is retained and included in request identity; cross-epoch overlap never becomes AlreadyMerged. |
| F06 | Zero-weight identities, epoch-specific content digests, permanent removal tombstones and lifetime capacity survive migration without source mutation. |
| F07 | Thirteen malformed binding, generation, epoch, width, first-layer and revision requests refuse before migration work; three setup decodes and one setup feature call remain real. |
| F08 | Five labelled private-state faults refuse without source mutation; successful internal feature calls before top-level refusal retain completed status. |
| F09 | Removal after migration exactly matches statistics rebuilt from the remaining rows with one fixed anchor; removed identities cannot reappear. |
| F10 | One actual observation at D=512,H=255→256,K=16 retains checked integer arrays and exact objective; no maximum-shape solve or full prediction occurs. |
| F11 | Conflicting targets at the same observed input retain an 8q² data-error floor; actual regularized rounded candidate has total24q², distinct from the data-only minimizing head. |
| F12 | Two equal old S/B/c aggregates yield different actual new cross/target moments, so old aggregates alone cannot reconstruct a new feature map. |

All feature choices and target values are hand-specified finite fixtures. F02 demonstrates a representational difference within this tiny artifact family. F03 prevents treating regularization sharing as new span. F11 separates the attainable data-only floor from the actual regularized quantized output. F12 requires retained observations for new-feature moments. None is a held-out multi-agent utility estimate.

F10's 596,256 bytes count only packed i128 S, B and c arrays for p=257,K=16. They exclude original observations, both artifacts, temporary/rebuilt states, factorization storage and process RSS. Its declared identity capacity4096 is not4096 executed observations. It never calls the maximum-shape solver.

## Actual call accounting

The existing test-only thread-local RAII trace surrounds the real artifact decoder, hidden extraction, cached readout, full predictor, individual head-word quantizer and ridge solver. Instrumentation introduces no alternate model algorithm. Each finite scope begins before its fixture construction and ends at its original emitted record.

| Control | Decode | Hidden | Cached readout | Full predict | Quantized words | Solve |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| F01 | 4 | 16 | 16 | 16 | 0 | 0 |
| F02 | 7 | 9 | 6 | 4 | 3 | 1 |
| F03 | 11 | 10 | 8 | 4 | 5 | 2 |
| F04 | 6 | 8 | 6 | 6 | 0 | 0 |
| F05 | 9 | 7 | 0 | 0 | 0 | 0 |
| F06 | 3 | 5 | 0 | 0 | 0 | 0 |
| F07 | 3 | 1 | 0 | 0 | 0 | 0 |
| F08 | 9 | 9 | 0 | 0 | 0 | 0 |
| F09 | 3 | 5 | 0 | 0 | 0 | 0 |
| F10 | 3 | 2 | 0 | 0 | 0 | 0 |
| F11 | 8 | 9 | 6 | 4 | 3 | 1 |
| F12 | 5 | 4 | 0 | 0 | 0 | 0 |
| Total predicted before execution | 71 | 85 | 42 | 34 | 11 | 4 |

These classes are nested. Their sum is not a number of independent model invocations. All listed internal calls are expected to complete; top-level F07/F08 migration refusals do not retroactively turn successful internal calls into refused calls. F08's three S/B/c faults each re-extract two rows, the shape fault stops early, and the first ordered cached-feature mismatch stops after one new row.

Every real stock retry, partial aborted trace, exception, original stdout/stderr byte offset and JUnit entry remains retained. The finite qualification accepts exactly one complete record for each F01-F12 and no aborted new scope. If a stock retry creates more work, report that work; do not collapse it into this first-attempt table.

## Source, leaf and exact gate

Freeze the committed source tree, all three complete hepta-neuron/hepta-types/hepta-infer-core crates, original manifests/lock/configuration, relevant just/format/nextest scripts, existing ridge helpers/templates and this protocol. Compare current bytes to Git blobs and retain complete originals before execution. The leaf uses the already reviewed ridge leaf_templates, without changing package/lints/profile/used dependency declarations or package versions/checksums. Only unreachable package-specific nextest overrides are projected out; stock retry/timeout policy stays unchanged.

Use the existing ridge prepare_leaf_v1.py once against that new source freeze. It performs only checked copies and template validation. It does not invoke a model, compiler or test. The new feature runner then invokes this exact argument structure:

    just --justfile WORK/justfile test --manifest-path EVIDENCE/leaf-v1/codex-rs/Cargo.toml --locked --offline --release --lib -p codex-hepta-neuron --success-output immediate --failure-output immediate --no-output-indent --status-level all --final-status-level all

WORK and EVIDENCE are the absolute worktree/evidence paths in the frozen receipt. CARGO_TARGET_DIR is the new EVIDENCE/target-v1; compilation cache/results from a previous gate do not substitute for this binary. The original just recipe selects nextest's local profile. JUnit is read from EVIDENCE/leaf-v1/codex-rs/target/nextest/local/junit.xml, not from CARGO_TARGET_DIR. An unexpected prior JUnit stops execution and is retained.

All forty existing named Memory/edit/ridge regression controls and all twelve new controls must have actual passing, non-skipped JUnit entries. The complete scoped gate must exit successfully. The original ignored96-invocation head-comparison experiment remains ignored and is reported as a skip, never rerun to improve a number. A three-crate leaf does not establish the complete application's build or production qualification.

Read exact raw zero-indent marker lines, reject duplicate JSON keys/trailing content and retain raw lines with stream/line/byte coordinates. Compare every new control's actual counters to CONTROLS_V1.json. Bind the actual unique fresh target's neuron test executable and retain its bytes. Recheck all frozen worktree and leaf bytes after the original command, including on failure.

## Cost, failure and post-test work

The existing reviewed owned-process helper records the actual child PID, wait4 result, wall time, user/system CPU, host-raw RSS and I/O counters. The gate has the declared1200-second helper deadline with its existing bounded owned-child cleanup. The outer durable call retains terminal status and any infrastructure error. Whole-gate resource usage includes compilation and every scoped regression/control attempt; per-method wall diagnostics are not added to CPU or advertised as end-to-end training speed.

Any source, compile, test, collection, source-after or binary-binding failure leaves the original attempt failed. No automatic alternate solver, new data, wider threshold, filtered test command, replacement artifact or supplementary model run follows. A necessary correction is reviewed and given a separate source/attempt binding.

After a successful gate, run the required scoped just fix against the leaf with its same manifest/dependencies, inspect and retain every source delta, and transfer any accepted source edits back only after comparing the original worktree bytes. Then run the repository's just fmt against the integration base. Retain complete before/after bytes, distinguish tested source from formatted source, and do not run more tests merely after formatting. No Cargo dependency is added by feature expansion.

The final result must keep numerical improvement, new representational directions, source-use authority, durable adoption, held-out task value and reward admission as separate statements backed by their own evidence.

## Pre-execution attempt amendment

ATTEMPT_AMENDMENT_V1.md is part of this protocol. The operative runner also requires original JUnit and exact-name nextest status evidence of a first-attempt pass for every new control; missing traces never establish zero prior work. All twelve numerical controls and expected nested totals remain unchanged.
