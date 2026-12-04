# Runtime-bound local Circuit research components

This directory contains local research components for a frozen two-slot Cell circuit, prompt-based ridge routing, incremental router updates, and declared runtime-artifact verification. It is an explicit port onto the current native-owner development stack. It does not wire these Python experiments into the Rust online-learning owner, create a Replay grant, authenticate a user, or authorize Chain payment.

## Source boundary

Thirty-six Python files are copied byte-for-byte from the 37-file execution capsule at commit `7c85a33292d97e74d63d0490f4a32bc4641e1263`. The capsule's historical README is retained in the qualification directory. Two additional Python files from the same exact commit, `opaque_teacher_data.py` and `paired_opaque_teacher.py`, close relative imports that the original executed path did not call. They do not inherit the capsule's execution qualification.

The current module tests and import-closure scan are recorded separately. The source manifest lists every byte hash and original Git blob. Adding modules changes the source-directory identity used by `coding_sft`; use a freshly bound plan rather than migrating an old state silently.

## Available entry points

Run with `PYTHONPATH=scripts`. These modules are present:

- `python -m cell_experiments.runtime_artifacts MATERIAL_ROOT MANIFEST.json ROOT...` creates a new declared-file inventory.
- `cell_experiments.online_v4.circuit_bundle.fit_bundle` fits a local router from authorized training records.
- `cell_experiments.online_v4.circuit_bundle.load_predictor` loads the bound Cell artifacts and router for visible-input prediction.
- `python -m cell_experiments.paired_freeze` freezes a candidate before separately received future evaluation records.
- `python -m cell_experiments.paired_cold` runs parent/candidate in separate fresh processes and retains observations.

The historical README also describes a broader `paired_loop` wrapper from the old research branch. That wrapper is not part of this extraction; those old CLI commands are not current entry points. This port deliberately retains the original computational components rather than merging the old branch's unrelated history.

## Runtime-bound append

```python
from cell_experiments import runtime_artifacts
from cell_experiments.online_v4 import circuit_bundle

manifest = runtime_artifacts.load(manifest_path, expected_manifest_sha256)
bundle = circuit_bundle.fit_bundle(
    records, models, graphs, budget, model_materials, output_directory,
    router_update="append_runtime_bound",
    runtime_artifacts_manifest=manifest,
    runtime_artifacts_root=runtime_materials,
    expected_runtime_artifacts=expected_manifest_sha256,
)
predictor = circuit_bundle.load_predictor(
    bundle, model_materials, runtime_artifacts_root=runtime_materials,
)
try:
    prediction = predictor.predict(visible_record)
finally:
    predictor.close()
```

Resume also requires the independently retained previous-state path and digest. A changed runtime manifest, changed source identity, or profile upgrade/downgrade requires a new qualified epoch. The old `batch` and `append` profiles remain explicit unbound research profiles.

The declared runtime profile verifies recorded installed files of NumPy, Torch, Transformers, PEFT, Tokenizers and Safetensors, the Python version, and interpreter bytes. Its file reader requires descriptor-relative `O_NOFOLLOW` operations and refuses unsupported platforms. Paths remain local; portable identities contain relative material paths.

## Qualification limits

The circuit uses two model invocations and either relays the first output or leaves the slots disconnected. It is not evidence of spontaneous neural organization. The router learns on fixed lexical features; its update does not update the Cell backbone weights. It cannot establish that arbitrary heterogeneous model latent spaces interoperate.

The original runtime-bound demonstration used a 1,224-parameter engineering Cell and two development inputs, with one success and one failure. It performed 12 actual generations, six model loads, two append processes and one cold prediction. It did not establish a future-holdout gain or an end-to-end advantage over BP. The original source, runtime and experiment records remain historical evidence, not a new run of this port.

`runtime_closure_complete` stays false. Before/after file checks and installed RECORD coverage do not attest every import hook, already-loaded object, shared library, driver, host state or change-and-restore race. Owner-controlled immutable execution material is still required. Full-file hashing, load, evaluation, failed attempts and serialization have real costs.

Current tests are engineering controls. Scripted Cell fixtures and locally generated tiny models are not independent external users, permissionless learning, paid useful work, WAN execution, or a foundation model. The native authorized-capture and cross-owner-consumption work has separate source and acceptance gates.
