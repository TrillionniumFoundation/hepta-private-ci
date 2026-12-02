# Agentd Cell Circuit: retained native checkpoint

This checkpoint implements actual optional Agentd ownership of a frozen Cell
Observe/Decide circuit. The real Agentd package run reported **289 passed,
6 skipped, zero flaky results**. The selected Circuit run reported 9 passed,
including two tests that failed their first fixture-start attempt and passed
their second attempts. Those failures are preserved; this checkpoint is not
reported as uniformly retry-free.

## Source recovery and evidence identity

Baseline: `976a066054d7ced46319d8a3d60373b250a46859`.

The 26 changed source files in the recovery commit match the actual native
inventory byte for byte. The earlier assembled local source commit was
`5c79d8ed5617709fa043e36f454e7f2b91ee66c7`; its unpublished Git objects were lost
in a transient workspace reset. The new commit mechanically restores surviving
source bytes and has a new identity. It does not claim that the old commit was
published or that recovery reran a test.

The complete original archive remains at
`/home/qian-qi/cell-circuit-qualified-checkpoint-17dd.tar.gz`, 2,865,998 bytes,
SHA256 `dbfc79c2006d18f9056064ee7d73c096cb43849e6d8d231d965b0bd14f16ea1e`.

The native inventory covered 10,494 materialized source files, SHA256
`7cbd02e661519c2865d451d5e3950ca5fb4a502020d60e07b8baeafbcbf857b8`.
The smaller [recovery-source-pack.tar.gz](recovery-source-pack.tar.gz) retains
all 26 exact changed files, command logs and receipts, and selected inventory
entries. Its original archive binding and per-file hashes are in
[RECOVERY_MANIFEST.json](RECOVERY_MANIFEST.json). The full inventories are in
the original archive; the smaller pack is not a substitute for the full
checkout inventory.

This recovery keeps the assembled snapshot. Its earlier review stages separated
the dense action port, observation/attempt codecs, claimed-work recovery,
computation admission, clock checks, indeterminate-dispatch fencing, frozen
route plan, actual runtime execution, host installation and native controls.

## What now executes in the real runtime

The host supplies an actual `AgentdCellEvidenceHandleV1`, a concrete
`FrozenCellActionHeadV1<D>`, a frozen route plan and the exact Agentd identity.
The bounded queue accepts capacities 1 through 64. `AgentdConfig` installs the
optional owner only alongside the configured Cell evidence owner and durable
Automation store. The required task is named `cell-circuit-owner`.

For each activation, the runtime durably admits one semantic computation
request before reading the source or executing the numerical owner. Only a new
admission dispatches work. Existing admission without retained response stays
pending; the readback API does not create an admission or repeat a model call.

Observe binds the original operation, semantic request and checkpoint. Decide
reads the completed predecessor's frozen observation. It does not query the
latest Cell state after a restart. Cold head bytes, full action binding, ordered
candidates and route policy all enter the interpretation checks.

The runtime retains the actual bounded response and its original cost before
completing a Circuit activation. It keeps an in-memory result until that exact
durable write is acknowledged. An uncertain admission acknowledgement prevents
fresh dispatch until original readback resolves it. Encoding failure after a
call also prevents a different request from silently replacing the attempt.

An indeterminate encoder result and the subsequent live-dispatch fence are
explicit unresolved responses. They remain recorded and read back unchanged,
but neither completes the Circuit. Their actual attempt counts are respectively
one encoder-owner attempt and zero head attempts, then zero further owner/head
attempts for the fenced request. No unknown result is relabeled as successful
completion, known NoGain or free computation.

Routing selects the first maximum Q24 action logit, or the explicit abstention
edge to `ExitAbstain`. It does not manufacture a probability from a logit.
All of this remains separate from effect authority, source enrollment and
useful-work reward eligibility.

## Native results and precise scope

The successful durable native job was `1a23706c185-e37d-333`.

| Actual command scope | Result | Command seconds | Nextest seconds |
| --- | --- | ---: | ---: |
| Neuron action-head controls | 5 passed; 287 filtered | 21.407 | 0.031 |
| Agentd Cell codec/runtime controls | 9 passed; 286 filtered; 2 flaky | 891.764 | 49.664 |
| Entire configured Agentd package | 289 passed; 6 skipped | 260.374 | 257.148 |
| Automation Circuit composition | 15 passed; 116 filtered | 18.524 | 16.546 |

The long first Agentd command includes compilation, not a long-running training
experiment. Build and test concurrency were both limited to two. The complete
source inventory was unchanged during the commands. All four new actual runtime
tests passed on their first attempt in the later full package run.

The two initial flaky controls were
`indeterminate_attempt_and_live_fence_never_complete_or_repeat_encoder` and
`real_run_freezes_observation_executes_head_once_and_cold_reads_exact_response`.
They first failed the 10-second fixture readiness wait under the cold-build
startup conditions. Original first failures and second passes remain in the
logs. No claim is made about the six package tests that the configured run
skipped.

The four new runtime controls exercise real Agentd startup, Fleet state,
SQLite evidence and Automation ownership, including frozen source readback,
wrong-checkpoint rejection, existing-admission/no-response refusal, generation
fencing, and an indeterminate first encoder whose next physical call would
succeed if the live fence failed. The expected original attempt and zero-call
fence are checked in retained evidence and exact replay.

Automation composition additionally covers computation admission, response
recovery, original routing, migration, clock regression and claimed-work
recovery. The actual filter includes both `binary(circuit_v2)` and
`test(circuit_v2)`, so it executes the integration-binary clock/recovery cases.
All 68 materialized Automation files were identical between this 15-test run
and the later Agentd qualification snapshot.

The external AppServer fixture was an existing `codex` binary built from
`84f3e4eba54ebab638a38d994242aa46b95adbf6`, SHA256
`278e603f3eb0cb80ec799229ce40595d1b05cdbc8960ae7e4be76827a86a5683`.
The current Agentd crate was compiled for these tests. The fixture CLI itself
was not rebuilt. Cached V8 150.4.0 archive and binding hashes are retained in
the native receipt. This qualification does not claim a current full CLI build.

## Preserved failures and unresolved finalization

The archive preserves the first accidentally 30-second-limited preparation,
the original SQLx dynamic-query lifetime compile error, and a filter that only
selected the library cases. A later static SQL fixture correction and the
proper integration-binary filter produced the actual 15-test result above.

The final scoped fix/fmt followup has unresolved launch acknowledgement:

- Original job: `1a23720c851-e37d-487`.
- Original idempotency key: `cell-circuit-finish-gate-17dd-v1`.
- Request digest:
  `1c3f2cfa326bcaf82a006d9d726808856a72ff2edb452a230468ed9537ac3ffd`.
- Readback reported a missing remote job directory; cancellation did not confirm
  termination. No replacement-key redispatch was performed.

Consequently **the required final fix/fmt gate is not claimed complete**.
The qualified source retained here still uses the actual tested 10-second
fixture wait. A proposed 30-second fixture-start wait and a timestamp comment
belonged to the unresolved followup and are not folded into this checkpoint.
This status concerns that original followup; it does not erase the completed
native results retained above.

## Boundaries still open

- Durable uniqueness is within the same actual owner database, not global
  exactly-once execution across copied/rolled-back databases.
- A live dispatch fence does not establish cold backend quiescence or resolve
  a physically unknown remote computation.
- Generic stored hashes do not authenticate a producer, user or training grant.
- Tool-output capture, persistence authorization and learner enrollment are
  separate stages. Default runtime configuration does not activate this owner.
- This frozen Observe/Decide composition is not evidence of spontaneous learned
  circuit topology, independent-user scaling or foundation-model generalization.
- The baseline's terminal-completion replay guard must be reconciled with the
  existing main-branch fix before a normal landing; this snapshot does not
  silently overwrite that newer main behavior.

The checkpoint is reviewable implementation and original evidence. It does not
declare the distributed training objective or all merge gates complete.
