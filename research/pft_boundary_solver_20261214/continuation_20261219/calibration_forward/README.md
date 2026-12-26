# Actual calibration forward for the two fixed CE-ray candidates

This experiment closes the remaining physical execution check after the
cache CE-ray run. It loads the original parent checkpoint into a private F32
model instance, performs a fresh canonical model forward, installs each fixed
candidate, reads back its actual parameter words, runs a complete forward
again, and restores the parent. It never modifies the stored model file.

The data are the previously exposed adaptation/protection calibration splits.
Their labels are available for this experiment, so mean NLL and top-1 accuracy
can be measured. These measurements are descriptive calibration outcomes,
not new holdout gains. Neither direction is selected as a winner.

## Frozen input chain

The protocol fixes the completed cache RESULT SHA:

    d9973491917be4c25519be0db87f7565db82ec373d47eaf7153183e5ee638a57

It also fixes both candidate artifacts and their byte counts:

| Candidate | SHA256 | File bytes |
|---|---|---:|
| N_rho1e-06_beta16 | db00e7bed07a57e5e7dea1178c627eeb08fc23a4545ccffac59c578e7f5e7710 | 1608750 |
| Q_parent_gradient | d2e0bdc1989880eec1153d40247d554684e394697fc44b1ae15be5a95d1c2c79 | 1608785 |

Admission checks the RESULT protocol ID, its five source hashes, original
training/cache input identities, both proposal identities, candidate SHA and
sizes, class order, finite values and array dtypes/shapes. The cached training
arrays are not loaded by this forward runner.

Only adaptation_calibration.npz and protection_calibration.npz are opened from
the original INPUT_MANIFEST. Their full file hashes, row counts, context/label
dtypes, token bounds, deterministic positions and context-plus-label row hashes
are checked. No training, test or old final NPZ is opened. The original manifest
contains metadata for its other splits; those files are never traversed.

The checkpoint has F16 storage and the loaded model uses F32. This follows the
unchanged original natural_runtime.load_model implementation: construct an F32
model, then load the pinned safetensors state dictionary. The original config,
checkpoint and two worker source files retain their exact old SHA values.
All symlink inputs are rejected; the verified regular model target is used.

## Canonical forward and physical update

Each batch calls GPTNeoXForCausalLM itself with the original 128-token contexts,
eager attention, inference mode, use_cache=False, output_hidden_states=True and
logits_to_keep=1. Every context traverses the complete backbone. The last-token
head evaluates all 50304 vocabulary columns. The API avoids allocating
unneeded logits for the preceding 127 positions; no cached hidden feature is
used for the actual forward.

The unchanged original ParentIdentity performs the installation:

    RN32(RN64(parent_F32_rows + delta_F64.T))

It verifies the installed words, immutable vocabulary complement and all
other parameters. When the frozen NPZ contains simulated installed rows and
effective deltas, they must agree byte for byte with the actual Torch readback.
The context manager restores the parent in finally and verifies restoration
before any completed proposal report is published. A final full parameter
hash must equal the freshly loaded parent hash.

Each candidate is compared to a fresh parent forward in this same environment.
The result reports NLL, accuracy, both KL directions, parent top-1 changes,
parent-winner margin, and the actual-versus-affine logit residual. It also checks
whether hidden-state words remained unchanged. These residuals apply to these
calibration rows and these installed points only. They are not a uniform-alpha
rounding bound or a guarantee on unseen inputs.

## Runtime qualification

DEPENDENCY_PREFLIGHT.json records the bounded read-only checks. The historical
/home/qian-qi/.venvs/rocm10/bin/python no longer exists, and .venvs was empty.
The system Python 3.12 had no Torch/Transformers/safetensors/tokenizers and its
NumPy extension could not import. No existing environment was modified by the
preflight. The old remote worker files were also absent, so original_worker
contains their exact Git-pinned copies.

The new experiment requires Torch 2.13.0+cpu and Transformers 4.57.3. The older
execution used Torch 2.13.0+rocm10.0.0. The old runtime qualification and error
budgets are not transferred. The original loader's fresh canonical/head parity
probe is executed again; actual Python, NumPy and safetensors versions are
recorded. Root separately provisions and qualifies the dedicated environment.

The scientific source freeze includes this runner, PROTOCOL.json, and the two
original worker files. The runner verifies their hashes before compiling the
worker source bytes directly; it does not consult old worker bytecode.

## Planned invocation after environment qualification

The following is the registered command, not evidence it has been executed.
Use the independently qualified task-local forward_venv. The source manifest
SHA below belongs to this frozen revision and must be updated if a reviewed
source change produces a new freeze.

    OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 \
      HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 \
      /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219/forward_venv/bin/python -B \
      /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219/calibration_forward_v1/calibration_forward.py \
      --model /home/qian-qi/models/116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1__model.safetensors \
      --config /home/qian-qi/HeptaRuntimeTasks/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json \
      --inputs /home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-preparation-v1/inputs \
      --source-manifest /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219/calibration_forward_v1/SOURCE_FREEZE.json \
      --source-manifest-sha256 65381d1db50aa5512a346908f8d8c197dda63110f135e529730c7e02d7fdec0d \
      --ray-result /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219/cache_run_v3_f16/RESULT.json \
      --ray-result-sha256 d9973491917be4c25519be0db87f7565db82ec373d47eaf7153183e5ee638a57 \
      --out /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219/calibration_forward_run_v1

The complete parent plus two-candidate run performs 1920 calibration prompt
forwards, 245760 input-token visits and 120 canonical calls with batch 16.
The unchanged loader additionally performs its two small backbone probes,
with 32 token visits. Both costs are recorded separately. Suggested limits are
900 seconds and 8 GiB; there is no automated retry or scheduled continuation.

STARTED.json, PARENT.json, per-candidate reports and the observation NPZ files
provide partial evidence. Runtime exceptions retain FAILED.json and completed
artifacts. CALIBRATION_FORWARD_RESULT.json is written only after all input,
source and final parent identity checks complete. A timeout is not a completed
or restored experiment.

## Local checks and remaining gate

Five NumPy/source admission regressions cover row identities, the exact
calibration file allowlist, registered result/candidate hashes, complete
vocabulary scoring, a deliberately perturbed unwritable logit, and importing
only the verified original worker bytes.

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
      python3 -B -m unittest -v test_calibration_forward.py

These tests do not load Torch or execute the real model. LOCAL_VALIDATION.json
states that limit explicitly. Actual runtime compatibility, installation and
full-model execution remain subject to the dedicated-environment run.

