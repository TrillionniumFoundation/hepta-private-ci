# Temporal proper-kernel fitting study

This is the frozen implementation and protocol for a new exploratory temporal
credit study, based on main commit
`494689d10dde0883f9140b9ed6c42f1c97833fac`. The design follows the earlier DEV
results and examines conditional joint-law fitting in the existing public
integer-observable restoration task. It has its own training replicates and
TEST namespace. It does not modify the media-CV NDU study, train the delivery
NDU objective, or establish natural-language semantic capability.

## Actual evidence at this commit

All 61 declared source files plus the new manifest were checked byte-for-byte.
The original 49 scientific files and their old manifest remain unchanged.
Eleven new modules/tests add the plan, complete-mask training, exact checkpoint
continuation, five-part qualification, full endpoint registry, actual codec
evaluation, strict collection and analysis.

`just fmt`, Ruff formatting and the complete Ruff `F` check actually passed.
Ten new ASTs were preserved exactly; the registry test changed only by removing
an unused `import json`. An independent comparison using one parser on both
original and final text confirms that exception and all remaining AST nodes.
The formatting and recovery receipts are in `reviews/`.

The root review passed. Six **pure synthetic analysis contract tests** actually
passed, with no failures, errors or skips. Those tests checked the full
13,440-cell contract, 21 metrics and 96 paired contrasts without executing a
Torch model. Their exact receipt is
[`reviews/TEMPORAL_SEALED_ANALYSIS_REVIEW.json`](reviews/TEMPORAL_SEALED_ANALYSIS_REVIEW.json).

The complete **52 Torch component tests and four actual ancestor qualification
cohorts are pending** at this publication stage. Qualification is not inferred
from code review, formatting or the six pure tests. The 24 formal training
endpoints and complete 13,440-task TEST population have not run. No trained
performance, temporal benefit or global optimality result is asserted here.

## Frozen comparisons

Four original pinned ancestors receive both new training replicates,
2026120801 and 2026120802, under all three conditions:

| Condition | Shared forward steps per path | Adam updates | Conditional tasks per run | Latent paths per run | Core transitions per run |
| --- | ---: | ---: | ---: | ---: | ---: |
| H1-U24 | 1 | 24 | 360 | 1,440 | 1,440 |
| H3-U24 | 3 | 24 | 360 | 1,440 | 4,320 |
| H1-U72 | 1 | 72 | 1,080 | 4,320 | 4,320 |

Each update averages all 15 input masks of one source at fixed parameters
before one generator-only Adam step. All runs use the same 24 TRAIN sources.
H1-U24 and H1-U72 share exactly the first 24 cases, initialization and owned
noise, and must agree at update 24 in model, buffers, execution state, Adam
state and history. H3 shares the initial task/noise identities but takes extra
transitions. H3-U24 versus H1-U72 matches the number of core transitions,
without claiming equal optimizer, decoder or total execution cost.

The formal training population is 24 runs, 960 updates, 14,400 conditional
tasks, 57,600 latent paths and 80,640 core transitions. The existing step size
is 0.5, so H1 advances total time 0.5 and H3 advances 1.5.

The objective remains the existing `kernel_cv_k4` proper joint-kernel score,
with four particles, exact text Rao–Blackwellization and complete pathwise,
hit-score and raw-emission correction terms. The canonical score is retained
separately from the gradient surrogate's numerical value. Kernel bandwidths
are 0.1, 0.3 and 1, and emission sigma is 0.035. Generator-only Adam uses
learning rate 0.001, betas (0.9, 0.999), epsilon 1e-8, zero weight decay and
global generator clip 5. Actor and critics remain frozen. Actual absent
gradients remain `None`; numerical zero tensors remain tensors. Preclip
evidence is retained without interpreting a clip factor as an Adam update
ratio.

## Untouched TEST and collection

The complete 28-model registry consists of all 24 final endpoints and the four
initial ancestors. Each is evaluated under H1 and H3 on a new namespace with
16 sources, all 15 masks and four particles. This gives 13,440 conditional
tasks, 53,760 latent paths, 107,520 core transitions, 53,760 four-modal bundles
and 215,040 media files. Text, PNG, PCM audio and lossless APNG are actually
written and read back. TEST starts only after all training chains, exact H1
prefix comparisons and the full registry pass; there is no endpoint selection.

The primary statistic is the proper joint kernel U statistic at K=4, with
larger values better. All 48 primary temporal/compute-matched contrasts and
48 trained-versus-initial contrasts are reported across both evaluation
horizons. The 21 declared metrics retain negative U estimates and predefined
undefined-value denominators. The 2,000 source-cluster bootstrap resamples use
seed 2026120803 and common source indices. The two training replicates stay
separate. Intervals are conditional source summaries, with no multiplicity
adjustment or retraining-distribution coverage.

The full scientific design is in [`PROTOCOL_REVIEW.md`](PROTOCOL_REVIEW.md),
and all role/seed/count identities are in
[`TEMPORAL_PROTOCOL.json`](TEMPORAL_PROTOCOL.json). The latter's canonical
payload hash and formatted file-byte hash are deliberately distinct.

## Reproduce from the sealed source

| Binding | SHA256 |
| --- | --- |
| New `source/TEMPORAL_SOURCE_MANIFEST.json` | `584493e73331fd028c8a2568abacf56116d66be0b7c68d02f372cb8aae3b6145` |
| Original `source/SOURCE_MANIFEST.json` | `36303c54bf4b34043eabc877824888a3eaa782f99029343a67dddba1e9aa2cb9` |
| Protocol canonical payload | `9774fdd75a5a1df8a15e49408fe72119c4b66e3283ee54c0cf4fcf0b7fa7e7a5` |
| Protocol JSON file bytes | `c5865bd77809fe5dd60a0d87c13236e8b0b7aa534b04de5db5568be9de2f365b` |

The `source/` tree has the exact original import layout and 62 files. No
source bytes have been reformatted after sealing. `inputs/CHECKPOINTS.json`
and `inputs/PUBLIC_SOURCES.json` contain the four ancestor pins and fixed
repository URLs. Old proper-fitting qualification is not used to admit this
study. A fresh same-source/runtime five-part qualification is required.

Use the `source/` directory as the Python package root. With `TEMPORAL_PY`
pointing to the selected interpreter and the other variables pointing to new
input/output locations, the first component entry is:

```bash
"$TEMPORAL_PY" -B -m experiments.multimodal_output_portfolio.joint_hepta_20261029.temporal_fitting_run_v1 qualification-tests \
  --source-manifest "$PWD/TEMPORAL_SOURCE_MANIFEST.json" \
  --source-sha256 584493e73331fd028c8a2568abacf56116d66be0b7c68d02f372cb8aae3b6145 \
  --inputs "$TEMPORAL_BUNDLE/inputs" \
  --protocol "$TEMPORAL_BUNDLE/TEMPORAL_PROTOCOL.json" \
  --output "$TEMPORAL_OUTPUT/qualification-tests"
```

The remaining CLI modes, exact collections and checkpoint handoffs are in
[`EXECUTION.md`](EXECUTION.md). Qualification comprises that test task plus
four ancestor tasks. Formal training accepts contiguous whole-update chunks
of at most 24; cold continuation requires the exact complete predecessor,
checkpoint bytes and scientific bindings. Failed or partial prefixes cannot
serve as completed continuation points. The default partition has 40 training
chunks; TEST has 224 complete logical cohorts. The provider must preserve the
full population within its 600-second, 240-MiB/32-artifact envelope, and
reconcile transport uncertainty with the original canonical job rather than
repeat scientific execution.

The original 66-member source/input/protocol bundle has archive SHA256
`94edf8f6d912b72f072ff30b92ba30e042c8a15043d375151c93bddaa31f4b3b`.
Its exact manifest is preserved as `ORIGINAL_SCIENTIFIC_BUNDLE_MANIFEST.json`.
The new `BUNDLE_MANIFEST.json` covers the files in this Git publication,
including explanatory documents and reviews; it does not alter the scientific
source or protocol identity. Large model/media outputs are not included at
this prequalification stage. This is an isolated research branch, with no
main merge or deployment.
