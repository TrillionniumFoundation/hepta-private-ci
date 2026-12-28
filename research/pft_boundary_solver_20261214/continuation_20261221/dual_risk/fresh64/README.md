# Fixed fresh64 actual-model evaluation

Status: preparation only. No new64 tokenization, real Torch/model import or
forward has been performed while preparing these sources. The six local review
tests use tiny NumPy arrays and fake tensors; they do not qualify model execution.

The fixed order is `design951` (primary), `lp`, `kappa10`. The first two archives
contribute their `ideal_update`, and the third uses the already exposed
`archived_kappa10_update`. Copying these sealed arrays performs no fitting.
`data/CANDIDATES.npz` contains `parent_rows` (28x128 F32), `writable` (28 int64)
and three F64 updates (128x28), named `<candidate_id>_update`.

## Freeze and execution

`PROTOCOL_TEMPLATE.json` binds the exact source and data files, fixed candidate
order, primary and gates. It is deliberately not executable: after publication,
the root coordinator must fill `source_commit`, change `status` to `SEALED`,
retain the fixed gates, and compute the external manifest SHA. Do not modify the
source, candidate NPZ or scientific protocol after that point. If a source
change is necessary, register and review a new frozen identity before evaluation.

The CLI defaults to `--mode preflight`. Preflight verifies hashes, the complete
input set, package versions and environment; it neither reads NPZ members nor
imports a model or tokenizer. Execution requires an explicit fresh output path:

```sh
python -B run_actual.py --manifest SEALED_MANIFEST.json \
  --expected-manifest-sha256 EXACT_EXTERNAL_SHA --model PINNED_LOCAL_MODEL \
  --mode execute --output NEW_OUTPUT_DIRECTORY
```

Use the absolute pinned Python environment and runtime resource admission from
`RUNTIME_PROFILE.json`. The runner applies BLAS/Torch thread limits and an
observation deadline; the external runtime must apply the declared CPU/memory
limits. Actual process RSS, phase wall/CPU time and started/completed backbone,
head, prompt and token counts are recorded. File-size accounting does not claim
network bytes or complete filesystem I/O accounting.

## Scientific and numerical invariants

- The public data protocol is a projection of private original SHA
  `91ae02d5624b074827b8c07bddb7d0d16dde9498af2dd18764b608f0438ebed8`.
  Only four host path/filesystem-version fields were omitted. Every original
  scientific value is unchanged: 64 starts `9472+160*i`, context128, fixed
  prefix/tokenizer and no fitting or selection on these rows.
- All 10 original target prompts, protection16, Alice64 and Shakespeare32 are
  read from immutable original archives. Duplicate checking compares all122
  previous context rows plus internal new64 duplicates. A failed check preserves
  the fixed input and failure; it never chooses replacement offsets.
- The six checkpoint/config/tokenizer files, stated revision, model state and
  full head checksum are fixed. Local revision provenance is bound by these file
  hashes; a directory name is not a separate revision certificate.
- The actual runtime uses the established CPU F32/eager semantics, `eval`, no
  gradient and no KV cache. It computes the backbone and complete50304-class
  head directly, with panel batches of16 and each teacher prefix separately.
  This is actual model execution, not a hidden-feature-only prediction.
- Installation is exactly `RN32(F64(parent_rows)+ideal_update.T)`, followed by
  direct in-memory row writes and complete-head word verification. It must not
  be replaced by an F32 update followed by an F32 addition. All parameter/buffer
  bytes, requires-grad state, empty gradient slots and module evaluation flags
  are restored and verified after every arm and again in the outer finalizer.
- Before any new64 forward, the newly loaded parent's exposed hidden, selected
  logits and label logits must match the frozen cache word-for-word, and its
  partitions/frozen masses must agree within the fixed arithmetic comparison.
  A mismatch stops evaluation; no fresh feature refitting is permitted.
- Every fixed candidate is evaluated regardless of its scientific gates. A
  failed restoration, interrupted deadline or evidence persistence failure stops
  later arms, which remain explicitly unstarted. All attempted failures remain
  in the records. Workflow completion and primary scientific success differ.

The original acceptance floor is0.95, not the0.951 construction value. Protection
limits are1e-5 logits,2e-5 NLL and zero top1 changes. Both exposed96 and fresh64
mean NLL increases must be at most0.01. Effective-feature and actual-observed
risk96 must each be at most2.5e-5, with risk defined as half the mean squared
writable-logit shift over96 rows. These are fixed finite-panel gates, without
an IID, pretraining-novelty, population quality or general speedup claim.

## Artifacts and public/private handling

`PARENT_STATISTICS.npz` preserves every panel's F32 hidden, selected28 logits,
true-label logits, F64 full log partition/frozen log mass, labels, frozen maximum
and argmax. It includes fresh64 hidden128 and contexts. Full-vocabulary array
identities and all rowwise parent/candidate NLL, forward KL and top1 outcomes
remain in the JSON. The full50304-column parent arrays need not be archived.

Each arm archives planned F32 rows, actual rows observed before restoration,
ideal and effective updates, and actual selected logits. Compact encoding is
allowed only after exact reconstruction matches every complete F32 logit word;
otherwise the full observed array is retained and that gate fails. Fresh64
covariance-coverage analysis therefore needs no additional forward calls.

`RESULTS.json`, `STARTED.json`, `SEALED_MANIFEST.json` and per-arm `RESULTS.json`
are private original receipts and may include operator filesystem locations.
`PUBLIC_RESULTS.json` preserves all numerical outcomes/failures while replacing
locations and binds the original receipt SHA. Publish only files whitelisted by
`PUBLIC_ARTIFACTS.json`, plus that public manifest. Raw private receipts remain
available for private review. No source file contains an operator login path.

## Bounded review

Six checks passed: compressed metrics with an unwritable true label; the F64-add
then F32-store rounding distinction; partial installation failure with verified
rollback and retained observed rows; external manifest mismatch before imports;
unsealed-template refusal; and public failure projection without host locations.
The original canonical observation and restoration sources are identified in
`RUNTIME_PROFILE.json`. Those old results do not qualify this new source image.
