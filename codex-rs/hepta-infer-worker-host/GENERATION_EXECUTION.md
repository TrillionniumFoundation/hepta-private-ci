# Completion-aware model execution

`model_worker::GenerationWorkerSessionV1` connects the admitted finite NDU
completion model to `InferenceWorker::run`. It pins one worker identity,
generation and complete loaded `ModelManifest` for the session.

## Host contract

1. Load the model through the existing worker boundary and admit the finite
   state model, task and validator configuration.
2. Construct `GenerationWorkerSessionV1` with that worker, model ID, execution
   configuration and finite model.
3. Call `plan()` and prepare an existing authorized `WorkerRequest` for that exact
   decision. The refinement index distinguishes different generation actions.
4. Call `execute` with the unchanged decision, request and host-owned
   `GenerationOutputValidatorV1`.
5. For a refinement, inspect the actual output and return its supported next
   state and observation binding. For emission, return `Completed` only after
   validating the required output against the pinned task.

The validator receives the actual `InferenceExecutionObservation`. Its evidence
must bind the pinned task, validator and observed output digest. The validator
must resolve and inspect the corresponding bytes in its artifact store; a
successful backend return alone does not establish task completion. These
digests bind records and do not authenticate the validator or prove its semantic
judgment. The embedding is responsible for admitting that trusted component and
for calibrating the supplied finite transition law.

## Execution behavior

The same request preflight is used by ordinary `InferenceWorker::run` and this
adapter. Invalid grants, expired requests, mismatched manifests, stale decisions
and repeated request IDs reject before modeled spending or dispatch. Physical
inference still goes through `run`, including its terminality, token and memory
checks. At most the admitted horizon plus one emission can be dispatched.

Once a valid step begins, its declared logical cost is charged exactly once.
A failed, cancelled or indeterminate worker result, or a worker rejection after
this admission, ends the session without retry or refund. Cancellation can occur
before the driver does any physical work. Invalid validator feedback also ends
the session. A stopped or sealed session cannot dispatch more work. Available
worker observations retain actual tokens and memory separately in the returned
receipt or failure observation; logical units are not a measurement of device
cost. Opaque worker errors retain the original error without inventing an
observation. A poisoned worker conservatively stops the session as indeterminate;
this also covers resource/output contract violations and does not prove that
physical computation is still running.

An observed supported refinement updates the state used by the next solver
query. Emission is sealed only with the explicit completion evidence. An
unaffordable current emission may still lead to a cheaper future one, matching
the finite solver rather than the old fixed-cost feedback profile.

The integration tests use an in-process deterministic linear driver and a
validator that reads its produced bytes. They test dispatch, binding, failure
and feedback behavior. A deployed natural-media validator/model and the normal
agentd composition require their own end-to-end validation.
