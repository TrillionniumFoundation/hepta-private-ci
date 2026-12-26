# inference.worker: implementation design

Parent: `docs/modules/inference.worker/TECHNICAL.md`. Lane: `LANE-B-RUNTIME`.
Status: actual App Server driver with durable admission and a separate local-model driver interface implemented; remaining target capabilities and independent acceptance are listed in section 8. Common requirements: `../EXECUTION_SEMANTICS.md` and `../TECHNICAL.md`. Canonical ownership and package predecessors are unchanged.

## 1. Source and work envelope

Roots: `codex-rs/hepta-infer-worker-host`.
Packages: `INFER-V4-T4`, `INFER-V4-T5`, `NEU-1-LOCAL-MODEL-BAKEOFF`.

Operation signatures below describe the target contract. Section 8 identifies the implemented native subset and remaining integration; names in section 2 are not automatically native API symbols. Preserve existing stores and APIs; do not create another authority or execution spine.

## 2. Public operations and contract details

`load_model(verified_manifest, resource_grant) -> LoadedModelHandle`; `run(request, lease, reservation, cancellation) -> ExecutionObservation`; `unload(handle, drain_deadline) -> UnloadObservation`. Existing pure validation/receipt APIs remain boundary primitives; they cannot be labelled provider execution unless a real runtime consumes the exact verified model bytes.

## 3. State records and transaction design

No authoritative fleet or grant state. Worker-local ephemeral state contains process/model generation, loaded artifact digests, bounded KV/cache handles, request handles and usage counters. Persistent model files belong to the artifact/cache owner; the worker receives read-only descriptors and verifies weights, tokenizer, preprocessing, quantization, license/SBOM and device/runtime identity.

## 4. Deterministic algorithm and scheduling

Verify request/lease/reservation compatibility before loading or generation; load once per admitted model generation; reserve accelerator/CPU memory; perform bounded inference; observe cancellation; emit output/usage and terminality through the control port. Model-load failures release only acquired resources. A lost channel is indeterminate, not a fabricated successful response.

## 5. Capacity and performance profile

Pilot maximum tokens uses the existing request bound with a stricter selected-model profile; concurrent loaded models and accelerator memory are explicit grants. Measure load/unload, peak/KV memory, token rate, p99 inference and cancellation under maximum input and repeated restarts.

Pilot ceilings are design targets, not measurements. Stricter canonical limits prevail. Bind actual schema/migration, host and measurements before composition; stateless modules prove absence rather than inventing state.

## 6. Concrete verification cases

- WORKER-01: changed tokenizer/weights/runtime tuple fails before inference.
- WORKER-02: request resource overflow and expired/revoked grant are denied before loading.
- WORKER-03: kill at every load stage does not leak locks, memory or descriptors.
- WORKER-04: actual model consumer proof includes binary/weights/device digests; a synthetic observation does not pass it.

These are required product test designs, not executed-test receipts. Each implementation supplies native test identity, exact input/output and independent oracle evidence.

## 7. Integration, rollback and capability ceiling

Attach Neuron's encoder only after the real-model qualification gate. The deterministic feature fixture remains available without claiming real-model use. Rollback cannot mix old checkpoints with new encoders; unload/drain precedes compatible reload.

Use all eighteen dossier receipt fields. Immediate revocation/stop remains effective across frozen snapshots. Preserve every applicable external gate; no generator self-acceptance, self-merge or self-release.

## 8. Current native implementation

- **Implemented entrypoints:** `run` in [codex-rs/hepta-infer-worker-host/src/native_run_control.rs](../../../codex-rs/hepta-infer-worker-host/src/native_run_control.rs); `load_model` in [codex-rs/hepta-infer-worker-host/src/model_worker.rs](../../../codex-rs/hepta-infer-worker-host/src/model_worker.rs). Actual App Server driver with durable admission and a separate local-model driver interface implemented.
- **State and recovery:** The native run invokes the private Agent/App Server once and commits matching terminal/output/optional-token observations through inference.control. Reopened uncertain runs return indeterminate without provider replay. Model-worker state delegates physical load/unload to an injected driver.
- **Source tests:** [codex-rs/hepta-infer-worker-host/src/native_run_control_tests.rs](../../../codex-rs/hepta-infer-worker-host/src/native_run_control_tests.rs), [codex-rs/hepta-infer-worker-host/src/model_worker_tests.rs](../../../codex-rs/hepta-infer-worker-host/src/model_worker_tests.rs). These are test identities, not execution receipts for this documentation revision.
- **Implementation and operating references:** [docs/readiness/LANE_B_NATIVE_HOST.md](../../../docs/readiness/LANE_B_NATIVE_HOST.md), [docs/modules/inference.worker/IMPLEMENTATION_MAP.json](../../../docs/modules/inference.worker/IMPLEMENTATION_MAP.json).
- **Remaining work:** Prove actual weights/device/memory behavior before claiming isolated local inference. Signed recovery and measurement source interfaces exist; target-host recovery, history retention, complete late-usage behavior and independent acceptance remain unqualified.

## 9. Explicit reference and current owner admission

The declared resident/KV/transient reference is
`model_resource_reference::InferenceWorker`, registered only for tests or
`experimental-local-model`. It preserves the synchronous driver/resource
oracles at the explicit reference module path. It does not replace the default
generic worker, signed local-model owner or measurement adapter, and expired
unsigned-policy cleanup is not a production permission.

The production intelligence handoff binds the compiled Codex digest and current
lifecycle generation to the Agentd durable effect owner. A synchronized fresh
Enter precedes physical send; duplicate/cold Enter is not another permit.
Unknown acknowledgement and later final-use failure retain capacity and do not
redispatch. Definitely-pre-effect abort stays AbortPendingOwner until the single
inference.control writer commits the exact negative acknowledgement. Once an
effect is possible, thread unsubscribe waits for durable terminal settlement.

The original run snapshot and compiled Codex digests remain distinct. Early
admission abort cannot become compiled execution authority. Compatibility
recovery rejects incomplete legacy runtime bindings; signed recovery
archive/actor checks and their output contract remain unchanged.

Source regressions cover owner identity/cold replay/crash cuts, negative
acknowledgement capacity, compiled handoff and cleanup ordering. Mocked cleanup
transports do not prove real lost acknowledgement or deployed history retention.
All product-execution, runtime-composition and independent-acceptance claims
remain unchanged.
