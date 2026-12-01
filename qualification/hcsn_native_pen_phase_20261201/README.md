# Frozen HCSN Pen phase inference in the native Agentd owner

This stage connects the existing **610-parameter, 24-cell HCSNPD01 model** to the real configured `SharedTerminalRuntimeOwnerV1`. It closes a specific numerical execution gap: an already registered model can be cold-loaded from signed registry and payload files, evaluated on its original raw input, and invalidated when its source or artifact becomes unavailable.

It adds no trainer, new training receipt, default selection, or evidence that a new smooth-circle model has passed a quality gate. The historical `TaskLossBackpropagation` / 2–16-cell publication contract and the tabular observation law remain separate.

## Numerical execution

The canonical `codex-hepta-neuron` module reads exactly 10,664 model bytes. It consumes one `[u8; 16]` trace: eight original x/y coordinate pairs in `0..=100`. Each call starts from zero state, executes the real analytic hit/reset and filtered-spike dynamics for 24 cells, builds the 48 mean/last features, and evaluates ten logits. A malformed model, mismatched SHA256, nonfinite value, invalid raw coordinate, or finite arithmetic overflow fails before returning a prediction.

The learned parameter count is 48 input weights + 24 biases + 48 channel gains + 480 readout weights + 10 output biases = 610. The two normalization means/deviations and 1,025 dual-price lookup pairs are additional frozen model data. This is a bounded classifier family; resumable streaming state and arbitrary new architectures are outside this stage.

## Existing owner path

`AgentdSharedReplayHostV1::load_pen_phase` uses the actual artifact owner, its signed CURRENT view, and `load_pinned_candidate`. The full V2 manifest digest remains the compatibility registry support commitment. The new family has fixed schema, runtime, device, objective and compatibility pins; the normalization commitment is checked against the actual model bytes.

The caller supplies an existing Replay policy identity. The owner reads Memory itself, requires the signed model lineage to commit the exact source owner, policy identity/revision, support digest, consumer workspace, parameter scope and artifact consumer, and repeats that current read at load and inference. Dataset provenance and Memory access are distinct commitments. These checks do not independently prove that a producer trained the model on the declared dataset.

`LoadPenPhase` and `PredictPenPhase` enter the existing bounded native actor. They share its queue, lifecycle/generation admission and 64-model cache with the original tabular family. The model reference remains an opaque process-local handle; no JSON model/token endpoint is added. Manifest vectors are bounded before admission to the queue. Multiple predecessor IDs are rejected for this fixed family because the compatibility registry represents only one predecessor edge.

Every prediction removes its resident entry before family, source and numerical checks. The adapter also takes ownership of both decoded state and cached bytes before awaiting Memory. An error or cancelled operation therefore destroys that state. Only a complete successful validation and finite prediction restore it; a cloned handle cannot revive a rejected model. Another owner cannot reuse the handle even when its trust material is otherwise identical.

Current dataset withdrawal, manifest expiry, owner availability, trust identity and signed registry prefix/eligibility are checked again before numerical execution. These are point-in-time reads, not an atomic transaction across Memory, registry and an external effect. Every result carries `AuthorityPosture::DENY_ALL`; final selection and effect authorization remain separate.

## Executed verification

All commands ran on the isolated ROG checkout at main commit `a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4`, with the source pins in `verification.json`.

- `just clippy -p codex-hepta-agentd --offline --lib`: exit 0, 13.091 s. Existing main warnings remain.
- `just test -p codex-hepta-agentd --lib --offline -E 'test(shared_terminal_runtime)' --success-output immediate`: 15 passed, 0 failed; 219 unrelated tests were filtered out. This includes seven new HCSN tests and eight existing native/tabular owner tests. The test phase took 3.153 s; the full first code-generation invocation took 411.314 s.
- `just test -p codex-hepta-neuron --test hcsn_pen_phase --offline --success-output immediate`: four passed, none skipped; full invocation 6.262 s.

The new owner tests cover signed durable fixture publication and raw inference; cross-owner rejection; live Memory source revocation; queue and resident bounds; wrong model family and bad coordinates; malformed signed family/source/normalization metadata and nonfinite payload; finite arithmetic overflow; damaged CURRENT registry bytes with no cached fallback; dataset withdrawal; and expiry after load. Dataset withdrawal is installed through the existing host-owned monotonic frontier API. No untrusted withdrawal RPC is introduced.

The eight original raw test rows `[0, 1, 24, 512, 1313, 1790, 2048, 3497]` reproduce the original scalar reader's 80 logits with observed maximum absolute difference **0** through both the canonical module and the actual owner path. Predicted classes and spike counts also match. The complete earlier scalar-versus-ATen comparison still contains one class disagreement among 3,498 examples; this migration test does not replace that evidence or establish a new model-quality advantage.

`validation.log.gz` losslessly preserves the full 426,873-byte terminal output, including original CR and ANSI bytes. Its decompressed SHA256 is `592a18d40de024152e633ae3184dd1b60b810fca6c6fd5ea796575f49646b3ca`. `validation-summary.txt` is a derived readable excerpt. Synthetic test signers and frozen fixture publication are not a new training attestation or a live user deployment.

The required scoped `just fix`, final `just fmt` and `git diff --check` all passed. A subsequent one-line restriction of an existing test fixture's signing field removed an introduced visibility warning; scoped Clippy and final formatting passed again, with every final source pin checked. No production access was widened and no behavior test was rerun after fix/fmt. `verification.json` preserves the tested and final pins, `formatting-diff.patch.gz` preserves their exact differences, and the two formatting logs retain the original terminal bytes. No complete required GitHub CI or Bazel execution pass is claimed by these scoped checks.
