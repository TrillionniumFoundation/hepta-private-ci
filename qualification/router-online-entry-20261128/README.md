# Persistent incremental router in the existing bundle entry

This follow-up connects the incremental router to the existing
`online_v4.circuit_bundle.fit_bundle` entry and to its original blind `Predictor`.
The preceding `qualification/router-online-20261128` package is unchanged. The
new mode is explicit: `router_update="append"`. Omitting it retains the existing
batch fit and output layout. Neither the paired production loop nor protected
owner intake, adoption, or FinalUse is enabled by this change.

The engineering integration passed 13 tests and a four-process persistence
exercise. Its provider was explicitly scripted. It made **zero neural-model
forwards**, and it does not establish a neural training speedup, learned-Circuit
superiority, new user transfer, or foundation-model scaling.

## What the existing entry now does

`fit_bundle(..., router_update="append")` uses the original `LocalCells`, graph
execution, business verifier, model manifests and bundle format. It fits every
declared graph only on the newly supplied A records, carries the frozen
objective's sufficient statistics forward, and places the cumulative router in
the returned and persisted `BUNDLE.json`. The original `Predictor` reads that
router through the original `_components` path. `batch/ROUTER.json` remains the
new batch's router and is never substituted for the cumulative model.

The output also contains `ROUTER_STATE.json`, a bounded state wrapper holding the
entire preceding bundle, token-input bindings and numerical state, and
`RESUME.json`, the receipt a caller can retain when the operation completes.
There is no mutable latest-state pointer. Resume requires both an absolute
state path and the digest independently retained by the caller:

```python
from pathlib import Path
from cell_experiments.online_v4 import circuit_bundle

second_bundle = circuit_bundle.fit_bundle(
    new_authorized_a_records,
    frozen_models,
    frozen_graphs,
    frozen_budget,
    model_materials,
    new_output_directory,
    router_update="append",
    previous_state_path=Path(retained_state_absolute_path),
    expected_state_digest=independently_retained_state_digest,
)

predictor = circuit_bundle.load_predictor(second_bundle, model_materials)
try:
    prediction = predictor.predict(visible_task)
finally:
    predictor.close()
```

The caller obtains the pin from the trusted completion of the preceding attempt
and retains it outside the mutable state it later opens. Reading a digest out of
that mutable state at resume time is not an independent pin. The cold-process
probe retains the completed child's receipt in its caller request and passes
the request digest separately to the next child.

The first append operation omits both state arguments. A supplied `parent` on
resume must equal the pinned preceding bundle's digest; otherwise the call
fails. The cumulative bound is 4,096 distinct task IDs and record IDs. Repeated
or replaced rows fail before model loading. The retained prior result remains
readable; retry does not dispatch an existing output directory again.

## Identity and preflight

Before constructing `LocalCells`, append checks the caller's state pin, the full
preceding bundle and its router bindings, prior token-input coverage, numerical
state, new record admission and duplicate identities. The original
`coding_sft.verify_model` checks actual base and adapter tensor bytes, tokenizer
and configuration bytes, required file inventory, and unexpected loadable
files. Both newly introduced runtime modules participate in the bundle's
existing `execution_binding()` source digest.

Resume requires the same ordered graph candidates, Cell manifests, tokenizer,
generation settings, budget, execution profile, feature map, ridge and cost
penalties. Changed model weights, source, graph, objective or runtime identity
requires a new fit. The feature map is still the original per-prompt normalized
lexical hash vector plus a regularized unit bias; all rows have equal weight
and the global ridge penalty is added once.

The `round03` comparison digest incorporates that comparison's current data.
It is therefore not used as a stable cross-round append identity here. Supplying
a RouterPlan whose execution binding differs from the current bundle runtime
fails explicitly. This patch does not silently replace or relax comparison
identity to make resume succeed.

The persistent file reader explicitly requires POSIX, a bounded regular file
and `O_NOFOLLOW` for the final path component. The independent content pin
protects the bytes being restored. This is not a claim of custody over every
parent directory or hard link. The default batch path retains its existing
platform behavior. Hashing these repository sources and model artifacts also
does not newly hash all installed Torch, Transformers, NumPy or tokenizer
implementation bytes; the pre-existing environment trust boundary remains.

## Executed evidence

The model files came unchanged from the repository's existing
`paired-consumer-circuit-20261123/CONSUMER_CIRCUIT_ORIGINALS.zip`, SHA-256
`08640f268030dbb74b97cc63f1631e510848c99b8522231314b1f2a9b5c83099`.
The new records are independently authored development fixtures. No archived
task ID or record identity was rewritten to turn a repeated historical task
into an apparent new example. Answers are produced by the explicitly selected
scripted callback; original business verification and numerical fitting run.
Archived score files are not replayed as new generation.

The 13 passing tests comprise the four existing router tests, five preceding
incremental-router tests, and four new bundle-entry tests. They cover cumulative
fitting and inference, full-prefix batch agreement, the unchanged default batch
layout, custom RouterPlan preservation, wrong or missing pins, changed source
epoch, altered tensor/tokenizer/generation files, unbound loadable files,
duplicate or replaced task IDs, inconsistent bundle/state contents, nontraining
rows, symlink/relative/nonregular state paths, and attempted output reuse.
There were no skips in that selected suite. The pre-existing CPU tensor
integration suite was not executed in this environment.

The separate-process probe executes two append calls and two ordinary prefix
refits. Every child starts a fresh interpreter, reads its pinned request, opens
the retained state when applicable, fits through the existing entry, reads the
persisted normal bundle, and invokes the original Predictor. Four prediction
callbacks per child are recorded separately from fit callbacks.

| Child | Fit callbacks | Fit call wall, seconds | Whole child wall, seconds |
| --- | ---: | ---: | ---: |
| Append, first row | 4 | 0.024086 | 0.274272 |
| Append, second row | 4 | 0.024158 | 0.303618 |
| Batch, first prefix | 4 | 0.025343 | 0.228136 |
| Batch, second prefix | 8 | 0.031629 | 0.230110 |
| Append total | **8** | **0.048244** | **0.577890** |
| Repeated batch total | **12** | **0.056972** | **0.458246** |

The fit-call timer includes state open/read/JSON decode, validation, model
loading through the selected provider, graph searches, numerical work and
bundle/state serialization. The outer child timer also includes interpreter
startup/import, prediction probes and process exit. Whole-child time was higher
for append in this tiny scripted exercise. These timings are retained without
calling them an end-to-end acceleration result.

In scripted mode, `fit_model_loads=2` counts calls to the substituted loader. It
checks the original model file hashes but does not parse Torch weights or
construct a neural model. CPU seconds come from `time.process_time`, which sums
the process's threads; the batch CPU values exceeding wall time are not
single-thread CPU timings or independent evidence of an acceleration.

The second append regenerated zero prior rows. The maximum coefficient
difference from the full-prefix batch fit was `6.938893903907228e-17`; from an
independent augmented-system least-squares solve it was
`2.220446049250313e-16`. Both cumulative and full-prefix predictors selected
`connected` for the first prompt and `disconnected` for the second. The new
batch's router alone selected `disconnected` for the first prompt in the unit
integration control, so the cumulative-consumer check is not merely an artifact
name check. Model and tokenizer files matched before and after the probe.

Avoiding repeated historical graph callbacks is the demonstrated algorithmic
work reduction. It is chiefly a caching benefit. These results do not show that
rank-one RLS updates outperform solving a cached small sufficient-statistics
system. Numerical coefficient agreement is not a universal bitwise route
guarantee when graph scores are tied or nearly tied.

## Reproduce

From a complete checkout containing the preceding package and this follow-up:

```sh
PYTHONPATH=scripts python -m unittest -v \
  cell_experiments.online_v4.test_circuit_router \
  cell_experiments.online_v4.test_circuit_router_online \
  cell_experiments.online_v4.test_circuit_bundle_online

python qualification/router-online-entry-20261128/entry_probe.py \
  --provider scripted --output /absolute/new/scripted-probe
```

For new actual local-model forwards, omit `--provider scripted`:

```sh
python qualification/router-online-entry-20261128/entry_probe.py \
  --output /absolute/new/local-cells-probe
```

That default delegates to the original `coding_sft.load_predictor` and actual
generation, with observation counters around it. It requires the original CPU
tensor dependencies and performs no downloads. It uses the retained tiny
development model files; it is not a large-model or real-user qualification.
The current execution did not run that mode: local tensor dependencies were
absent and read-only remote runtime probes returned no successful result.
Unknown probe requests were not restarted and no remote training was launched.

The source base of the modified existing entry is the published
`c076d74a013a9be0b969fd42c3932fdcee74e3f0`; its original file SHA-256 was
`8db728268d5c7d965fee200b72d1b8d99f1641756c5ce8ddc35dc25e7d787d33`.
The full RouterPlan argument is compatible with the independently proposed
parent-plan preservation change; this follow-up does not change paired source
authorization.

Raw requests, outputs, state, Caller pins, model artifacts, tests, process logs
and exact executed Python sources are retained in `raw-evidence.tar.gz`. The
final repository formatter runs after testing, and AST equality is recorded.
Source-byte binding deliberately treats a formatting or source revision as a
new epoch: a state made by the archived executed source must not be presented as
restorable under different published source bytes. The source capsule preserves
the exact historical identity; reproducing with published source starts a new
fit and pins that new completion.
