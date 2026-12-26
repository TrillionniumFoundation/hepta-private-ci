# inference.worker hardening and evidence boundary

This is an implementation-status supplement to
`docs/modules/inference.worker/TECHNICAL.md`, not an activation receipt.
The remediation baseline is main commit
`a126987b84737dbc2ee2592442a314117bddb4a2`.
An implementation map's historical `sourceBase` is provenance; current-candidate
identity belongs to the generated CI receipt and must not be fabricated by
rewriting that provenance.

## Profiles

| Profile | Source status | Explicit limit |
| --- | --- | --- |
| HostedAppServerWorker | Production candidate using `native-app-server` | No activation or independent target-host acceptance inferred |
| LocalModelWorker | Signed experimental local-driver and measurement interfaces | Requires Cargo feature `experimental-local-model`; retains the current verified grant, shared nonce, device lease and load-instance contract |
| DeclaredResourceReference | Synchronous qualification reference, non-production | `model_resource_reference::InferenceWorker`, available under `cfg(test)` or `experimental-local-model` |
| LegacyReceiptBoundary | Pure validation of supplied values | Not execution, signed authority, billing or device evidence |

Cargo feature selection is a build/API boundary, not a permission grant. A
transitive dependency can enable a feature. A release inventory must inspect the
resolved feature graph and must not select the experimental local driver for a
production caller. Unit tests intentionally retain local negative tests without
making that API available in the default production library.

## Declared-bound reference lifecycle implemented in source

The historical synchronous resource contract is an explicit reference in
`model_resource_reference.rs`. Its sibling `_types`, `_neuron` and `_resources`
modules retain the original validation, Neuron projection and aggregate
process-local accounting. The public entrypoint is
`model_resource_reference::InferenceWorker`; the historical `model_worker`
module path is not an alias. The original 13 driver and four resource-manager
cases retain their oracles at this explicit reference module path.

The current default `model_worker` and signed `local_model`/measurement APIs
remain separate and unchanged. This reference does not override their authority,
measured-resource, cleanup or uncertain-lifecycle rules. In particular, borrowed
handle cleanup after unsigned-policy expiry below belongs only to this reference.

Before physical load, the worker reserves the manifest's entire nonzero
`maximum_resident_bytes` upper bound. Before a request, it additionally reserves
`maximum_kv_bytes + maximum_transient_bytes` using checked arithmetic. Every
loaded model and admitted workspace draws from the same generation-wide limit.
An injected driver must itself enforce these bounds; a post-execution memory
number is not OS/device enforcement or an attestation.

The RAII lease has two distinct drop semantics. Before physical entry, dropping
a lease returns definitely-unused capacity. After entry, dropping without an
observed terminal outcome retains the budget, records a quarantined reservation
and fences the generation. Allocation errors without a returned handle are not
proof that the allocator did nothing. There is no automatic unfence or refund
based on elapsed time.

Unload borrows the stored driver handle. The model is marked repair-required
before unload; an error retains both handle and reservation for cleanup retry.
Only a successful unload removes the record and releases resident capacity.
Cleanup remains possible after policy expiry, revocation or generation fencing:
it reduces resource use and cannot start inference. A successful cleanup does
not silently reset a fenced generation or clear unrelated unknown workspaces.
A device-reset notification can only fence the generation.

Local token observations use `Option<u32>`. `None` is unknown, including a
terminal response with missing accounting. Pre-dispatch cancellation alone may
report the observed zero `Some(0)`. The legacy v1 pure receipt API retains its old
zero sentinel for compatibility and must not be consumed as billing evidence.

The experimental Neuron feature digest has an explicit v2 domain separator and
binds the new workspace limits. Old v1 digests are not silently reinterpreted.
The inference.control-owned Neuron receipt format is not changed by this
experimental admission digest revision.

## Capabilities not established by the reference

The reference `ResourceGrant` remains an unverified experimental policy. The
reference has a synchronous driver, caller-supplied clock and pre-entry
cancellation snapshot. It supplies no `VerifiedResourceGrant`,
`VerifiedModelManifest`, `AttestedModelHandle`, `TrustedDeadline`, verified input
descriptors or physical async driver. Existing signed local-model and measurement
adapters keep their stronger and different contracts; they do not turn this
reference into a verified production owner. Production local execution and
independent target acceptance are not established here.

The reference model/operation records and resource counters are process-local. A
completed local request is not durably deduplicated, and process loss cannot be
reconciled from these counters. The current signed local-model owner and measurement adapter carry their own
versioned dispatch, handle, grant and inspection evidence. They do not make these
reference counters durable. Extensions must use the applicable existing
inference.control owner rather than another incompatible worker journal. It
must not reinterpret hosted App Server thread identifiers as local device
identities or use a timeout as proof of non-execution.

The required trusted OS/device memory observer, real weights/tokenizer/runtime
loading proof, live cancellation/deadline handling, multi-process reservations,
OOM/device-reset/load-kill qualification and independent acceptance remain open.
The resource snapshot is diagnostic state, not physical isolation evidence.

## Hosted recovery scope

Exact App Server thread-history reconciliation already exists in
`native_app_server.rs` and is used on uncertain reopen. It matches the original
operation, input, thread, session, provider and runtime binding and never starts a
new turn to recover the same operation.

The existing compatibility resolver, signed recovery archive and
NativeReconcilerActor keep their source, authority, freshness and revision checks,
as described in `RECOVERY_OPERATIONS.md` and the technical guide. They do not
accept a legacy dispatch with absent runtime/client binding. Deployment
qualification of missing-history resolution, later trustworthy token usage,
history retention and the complete monitoring surface is not established here. The ephemeral-thread history
retention and unresolved-effect operating contract in
`FINAL_USE_AUTHORITY_PORT.md` continues to apply. History loss is indeterminate,
not a terminal negative result and not permission to replay or reset a journal.

## Durable admission before hosted effects

The intelligence handoff binds the current lifecycle generation and compiled
Codex request digest through the existing authenticated handoff. The run
snapshot's request digest and compiled digest are different identities; they
are not compared as though they were the same field.

The Agentd effect owner persists and synchronizes Enter before returning a fresh
effect acknowledgement. Duplicate or cold-replayed Enter is an observation,
never another send permit. Before awaiting Enter, the worker consumes its
definitely-pre-effect proof and records that an effect is possible. Lost or
duplicate acknowledgement and a later final-use failure therefore retain
inference.control ownership and forbid automatic redispatch.

A definitely-pre-effect abort uses the same durable owner and existing single
inference.control writer. Reserved stop becomes AbortPendingOwner and holds
capacity until the exact negative acknowledgement is committed. Dispatching
requires the original pre-effect token; the public Reserved stop cannot bypass
that boundary. Changed binding, reason or revision cannot acknowledge another
operation. Negative admission evidence is not provider terminal evidence and
does not invent zero usage.

The thread lifecycle may unsubscribe while definitely Prepared, or after a
terminal outcome is committed through inference.control. It does not unsubscribe
an EffectPossible thread merely because a response or final-use check failed.
Transport shutdown remains bounded. Cleanup transport unit tests prove this
state-machine ordering; their labels do not establish that a real network lost
an Enter acknowledgement or that deployed history survives restart.

## Qualification and current status

The current `.github/workflows/inference-worker-qualification.yml` succeeds the
historical `hepta-inference-worker.yml`. It retains current whole-package
Linux/macOS source-head/base-merge jobs, runtime helpers, exact source guards and
permissions. Restored obligations include explicit no-retry execution, all three
owner binary/all-target checks, default and experimental strict Clippy, both
static platforms and the applicable current CLI refusals. Historical `--lib`
and removed CLI spellings are not reported as unchanged commands. The current
command recorder has a separate default 3600-second command bound within the
existing job budgets.

`scripts/hepta_inference_status.py` retains its original default three-owner
receipt contract. Current split jobs additionally use an explicit owner or
static scope, certifying only listed steps and observed JUnit files. One package
or platform never becomes whole-lane success. The receipt binds
source/base/tested commits and trees, exact Git source-blob IDs, lane/run,
per-step outcomes and SHA-256 hashes of retained JUnit files.

JUnit is retained from the runner's actual workspace
`codex-rs/target/nextest/local` store; the configured target-store location is
also checked. Stale reports are removed before the command. Missing, conflicting,
malformed, skipped, failed or zero-test evidence cannot become a successful
strict receipt. Original ignored tests remain declared; this receipt does not
silently reclassify them or assert that a future workflow will pass. Binary
compilation is not binary behavioral testing.

Tracked `CURRENT_STATUS.json` remains a conservative template. Local Python
receipt tests and formatting have separate exact-source reports. Registered
Rust cases, mocked transports and queued CI are not native execution receipts.
Real hardware, target-host composition, independent acceptance, activation and
release remain unobserved/false.

## Review and remaining sequence

Review the reference API migration separately from production owner and
single-writer changes. The default driver and signed local-model path retain
their current resource, grant, fencing and recovery contracts. All current tests
remain; old reference cases use their explicit new module path and feature.

Read exact source and merge receipts, resolve observed failures, inspect the
default/experimental feature graph and run registered ownership/Bazel checks.
Qualify physical limits, disconnect/restart history retention and signed provider
resolution before claiming deployment or independent acceptance. No source change
or receipt here grants production, activation, merge or release rights.
