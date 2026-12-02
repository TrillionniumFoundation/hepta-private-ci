# Agentd consumes an existing Cell owner

## Frozen implementation and validation scope

This stage starts from `fa54076c9cafffd1901b067ba73dec9c41cc7590` (#7965).
Before editing, main was read as `5cc8d01c1dd5f5db0b0672222de42b30f725a972`;
its complete `codex-rs/hepta-agentd` subtree equals that of the candidate base.
The existing call path is `main -> AgentdConfig -> runtime::run -> RuntimeTasks`.

The optional bootstrap accepts only a concrete `CellOwnerJournalV1<W>`, an
already admitted scope and the actual Agentd identity. The journal is moved,
not reconstructed from an exported DTO. The fixed scope must exist in its
actual owner and name the configured agent. This is correspondence validation,
not a new authentication rule for principals, definitions or producers.

`AgentdConfig` consumes the bootstrap once. The real `runtime::run` starts its
required task in the existing `RuntimeTasks` collection. A bounded process-local
channel carries operation/digest lookup keys only. Its private closure retains
the concrete owner; no externally implementable trusted-owner trait exists.
Each query checks actual host readiness/generation on both sides of the real
owner's `witnessed_checkpoint` call. The latter makes the fresh witness read.
These are separate observations, not an atomic distributed snapshot or an
ongoing guarantee. The original Cell shared frame and partition checkpoint
identities remain distinct in the returned evidence.
Capacity 1..64 bounds queued query count, not synchronous witness latency or
response bytes. The lifecycle test does not start a second spawn generation.

Dropping a waiting reader does not create or cancel durable work. Closing all
senders leaves the required task alive until host cancellation. RuntimeTasks
owns shutdown and joining; the channel closes when its owner is dropped.
No Cell journal mutation, recovery, model invocation, encoder call, principal
creation, training receipt, Neuron-V2 conversion or effect/reward grant is added.

## Behavioral gate

The test must invoke the actual public `run`, not only call the actor directly.
Use actual Fleet records, the real SQLite/AppServer startup, concrete Cell
journal and independent FileAnchorWitnessStore files. Model observations and
principal names used to seed this test are explicitly synthetic fixtures.
Exercise bounded queuing, an abandoned waiter, wrong scope/generation,
Starting/Running/Draining/Stopped transitions, a fresh witness failure, a
wrong operation digest, post-exit closure and cold readback. Compare the whole
Cell evidence and preserve unchanged journal/witness bytes after host exit.

Run the focused test first, then the changed package's normal native gate with
the repository's original profile. Record every compile/setup/test failure;
new API compilation absence is not a vulnerability baseline. Resolve the V8
pair through this source's normal package resolver and pin its official hashes.
Run required dependency-lock maintenance, scoped `just fix` and final `just fmt`;
do not run tests after finishing. Preserve command logs and source hashes.

## Remaining boundary

This closes only consumption of a real transferred owner by the actual embedded
host run path. Ordinary standalone main has no trusted Cell descriptor loader;
the original trajectory producer and real training writer remain absent from
this route. This read-only task does not constitute an online learning loop,
cross-user PoUW, or the Cell-to-Neuron-V2 identity/lifecycle bridge.
