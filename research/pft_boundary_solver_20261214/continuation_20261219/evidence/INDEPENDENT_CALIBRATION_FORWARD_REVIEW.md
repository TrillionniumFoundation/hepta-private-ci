# Independent review: registered calibration forward

Review date: 2026-12-19 (America/New_York).

## Decision and limits

No source-level blocker was found for running the two already frozen
CE-ray candidates on the two previously exposed calibration panels.
The submitted five regression tests passed independently, and five
additional independent mock check groups passed. The mock groups exercise
the actual pinned ParentIdentity implementation and the new orchestration
with a minimal NumPy-backed Torch interface; they do not execute Torch,
GPTNeoX, checkpoint loading, or any real data.

This review does not qualify the new CPU environment, establish actual
forward success, or close a fresh-holdout/generalization/decentralized-training
claim. It does not transfer the old ROCm runtime qualification. The original
five-test runner and both copied worker source files remained unchanged.

## Reviewed identity

| File | SHA-256 |
|---|---|
| calibration_forward.py | 87bbdf7f03dabb21d4a4c9d5af870c2c06da5027cef7e80106c1677aa92f6612 |
| PROTOCOL.json | 882d14bc747c2c87a1621510c661e68ec91cc24517bd1d7edfa11d15a9e4086a |
| SOURCE_FREEZE.json | 65381d1db50aa5512a346908f8d8c197dda63110f135e529730c7e02d7fdec0d |
| original_worker/natural_protocol.py | 78fea8859fef4acc32dca9cd28a7058ab6a270d7eb8f68aa2b37d7c8ef8b51ad |
| original_worker/natural_runtime.py | 91f2445dd3ae651906fc6712c3d79895e913bbd8fd47919a4a7a7a6550d9a450 |
| test_calibration_forward.py | 4bad3e01bc447ee8add7610324390c3d2804b1e0fcc6a71dd27ba161cda1541f |

All four files in SOURCE_FREEZE matched their listed hashes. The two copied
worker files were also compared byte for byte with the original
continuation_20261217/fresh_model/worker copies; both matched.
The regression file is recorded here as review evidence; it is not one of
the four runtime source-freeze entries.

## Input and permission boundary

The run admits the externally SHA-pinned source manifest, checks the exact
four-file source set, and compiles the verified original worker bytes
directly without consulting worker bytecode. Input admission rejects
relative paths, nonfiles and symlink components. Before declaring completion,
it rehashes admitted source and input files.

The ray RESULT is fixed to:

    d9973491917be4c25519be0db87f7565db82ec373d47eaf7153183e5ee638a57

Its protocol, source hashes, cached-input identities, proposal set and
scope flags must agree with the forward protocol. The two candidate NPZs
are additionally fixed by their own hashes and sizes:

| Candidate | SHA-256 | Bytes |
|---|---|---:|
| N_rho1e-06_beta16 | db00e7bed07a57e5e7dea1178c627eeb08fc23a4545ccffac59c578e7f5e7710 | 1608750 |
| Q_parent_gradient | d2e0bdc1989880eec1153d40247d554684e394697fc44b1ae15be5a95d1c2c79 | 1608785 |

Classes must be sorted, unique and in range, and both candidates must
share the same writable coordinates. Delta, optional installed delta and
optional installed rows have checked shapes, dtypes and finite values.
The runner does not choose a winner or alter either candidate.

load_calibration_inputs names only adaptation_calibration and
protection_calibration. It hashes and opens their two fixed NPZ files and
validates context/label integer types, token bounds, deterministic
positions, individual context-plus-label row hashes and their collection
hash. It reads the common input manifest, including that manifest's
metadata, but does not iterate or load any other split. The original
worker exposes broader loading helpers, but this runner does not invoke
them. Independent testing observed precisely the two allowed NPZ opens.

The stored model and config are read-only inputs. Writable state is a
private in-memory model and a newly created exclusive output directory.
No remote action, model loading, data inspection, or push was performed
during this review.

## Physical execution and restoration

The unchanged original loader constructs a CPU F32 GPTNeoX model and then
loads the pinned safetensors state dictionary with strict=True and default
parameter-copy semantics. This is the intended F16-storage to F32-runtime
conversion. It also checks the untied, bias-free output head, disables
gradients, selects evaluation/eager mode, and runs its original small
canonical-versus-direct-head probe.

The new runner requires the declared CPU Torch build, absent HIP/CUDA
runtime, fixed thread environment and offline loading flags. The original
loader requires Transformers 4.57.3. NumPy and safetensors versions are
recorded rather than assumed to match the old environment.

collect_forward calls the model object itself, with the complete
128-token contexts, use_cache=False, return_dict=True,
output_hidden_states=True and logits_to_keep=1. The intended implementation
performs the complete backbone followed by the last-token full-vocabulary
head. The code checks that the loaded model's signature explicitly exposes
logits_to_keep, then requires last-token logits of shape (batch, 1, 50304),
last hidden vectors of shape (batch, 128), finite values and F32 outputs.
No cached hidden features are used as the actual forward input.

Actual compatibility of this API and its numeric behavior remains a real
environment gate. The review checked invocation shape/flags using a
synthetic model; that is not evidence that Torch/GPTNeoX has run.

The original ParentIdentity retains selected parent rows and hashes the
full head, immutable head complement and other parameters. Installation
computes:

    RN32(RN64(parent_F32_rows + delta_F64.T))

It checks the exact installed F32 words, immutable tensors and represented
effective delta. The new wrapper additionally demands byte equality with
the frozen candidate artifact's installed rows/effective delta when
present. The update is temporary: the context manager restores selected
rows in finally and verifies the parent before completed proposal
artifacts are published. A final all-parameter hash must equal the freshly
loaded parent hash.

An independent mock used literal IEEE-754 F32 expected words near
half-ulp boundaries to distinguish this rule from prematurely rounding the
delta to F32. It confirmed the expected represented delta and restoration
after an exception in the installed body. This validates the original
Python control/data path under the mock interface, not the real Torch
implementation.

## Metrics and scientific interpretation

NLL, accuracy and both KL directions are calculated from all 50304
vocabulary logits. Labels come only from the already exposed calibration
panels. Per-row NLL, top-1, KL and parent-winner margin observations are
saved alongside hidden vectors and actual logits.

The strict tau margin check and the count of parent top-1 changes are
separate quantities. A tie can preserve the argmax's deterministic index
while failing the positive-margin requirement. An independent tie case
verified that these outcomes remain distinct.

The affine diagnostic is specifically:

    current_CPU_parent_logits
      + current_CPU_parent_hidden @ actual_effective_installed_delta

with the increment applied only to writable columns. It is compared
against the fresh candidate forward in that same CPU environment.
It also reports hidden-word equality and changes in unwritable logits.

Consequently, this diagnostic does not compare against the historical
ROCm cached hidden vectors/logits. It does not requalify the old cache's
numerical error budget, certify every alpha on the ray, or establish a
fresh-holdout guarantee. Those limitations are explicit in the protocol
and must remain explicit when the real result is reported.

A completed experiment may report negative calibration quality or a
failed preservation margin. The complete flag means the registered
computation and identity checks completed, not that all scientific
objectives or project blockers have passed.

## Cost and failure accounting

The planned calibration workload is 1920 prompts, 245760 input-token
visits and 120 canonical batches across the parent and both candidates.
The original loader's two additional small backbone probes account for
32 further input-token visits and are recorded separately.

Overall elapsed/process time begins inside execute, so it includes
admission, Torch loading, probes, physical installation, inference,
restoration, observation artifacts and final rehashes. It excludes
interpreter startup and the module imports preceding execute, as well as
serialization of the final result after its cost values are evaluated.
The admitted-file byte total is distinct file size, not measured network
communication or cumulative read/write traffic.

The suggested 900-second and 8-GiB budgets are external execution limits;
the Python runner does not itself install these resource limits.

The output directory must be new. Ordinary exceptions inside execute
retain FAILED diagnostics and already completed parent/proposal artifacts.
An independent end-to-end mock injected a failure during the second
candidate: the first candidate artifact remained, both installation
contexts restored the parent, and no completed result was created.

STARTED is written after source admission. Earlier source-admission
failure can therefore leave FAILED without STARTED. Interpreter/import,
output-directory creation, forced termination or process-kill failures
also require the enclosing job log. A forced timeout is not proof of
restoration or completion.

## Independent checks completed

The existing command was run unchanged:

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B \
      -X pycache_prefix=/dev/null -m unittest -v test_calibration_forward.py

Result: five tests passed in 0.283 seconds.

Five additional one-shot mock check groups passed:

1. Original ParentIdentity literal F32 words, effective delta and finally
   restoration after an injected body exception.
2. Canonical-call full contexts, exact flags, final vocabulary shape,
   batch accounting and refusal of non-F32 observations.
3. Tie behavior and parent-winner margins distinguished from top-1
   preservation.
4. Synthetic execute success with both fixed arms, restoration and
   complete-result accounting.
5. Synthetic late-forward failure retaining the first arm, restoring
   the parent and withholding a completed result.

The end-to-end mocks deliberately replace source/input admission and the
loader with synthetic fixtures; the separately executed five regression
tests exercise the real source/input admission functions. Neither mock
is a substitute for the pending real runtime experiment.

The machine-readable local receipts are stored in
INDEPENDENT_CALIBRATION_FORWARD_CHECKS.json. No frozen scientific source
was edited. The next verification remains the registered real CPU
installation and complete calibration forward, using this exact freeze.

