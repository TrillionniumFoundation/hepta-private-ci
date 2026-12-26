# Native inference recovery and negative admission evidence

This runbook describes repository behavior, not independently accepted provider
resolution. It complements `FINAL_USE_AUTHORITY_PORT.md` and the technical
guide. Preserve the original journal, provider identity and request ID; neither
a transport timeout nor policy expiry proves that execution did not occur.

## Current commands and identity

The historical `hepta-infer-worker --reconcile-only` option is not a current
command. The current signed recovery CLI is `hepta-infer-recovery reconcile` or
`hepta-infer-recovery retire`. Use its original execution-authority bundle,
signed terminal/usage receipt or signed two-person retirement, current authority
configuration, exact journal and original execution binding. Its optional
`--evidence-archive ABSOLUTE_DIRECTORY` selects the private archive; otherwise
the absolute journal filename has `.recovery-evidence` appended. Do not paste
prompts, signatures or credentials into CI logs.

That CLI uses the existing signed verifier, bounded create-only archive and
`NativeReconcilerActor`. Complete evidence is synchronized before actor
admission. Failed archive IO or changed, aliased or incomplete bytes block that
admission. The filesystem adapter remains Unix-only; there is no cross-platform
archive bypass or additional writer.

The trusted-host compatibility library entrypoint is
`AppServerModelDriver::resolve_indeterminate(control, id, expected_prompt)`;
`resolve_with_provider_receipt` is its explicit signed provider counterpart.
The current production plan-bound actor is a different boundary. Compatibility
recovery first rejects missing, Reserved, undispatched, pre-stopped/rejected,
governed/protected, reconciled or retired records, then requires the complete
original runtime/client/prompt binding. It has no `context_query` argument.
The old all-None legacy dispatch is now refused rather than accepted as an
indeterminate recovery request. Retaining this stronger refusal is an explicit
API/oracle adaptation, not unchanged behavior.

## Outcomes and owner boundaries

| State or evidence | Applicable behavior |
| --- | --- |
| Unknown ID or Reserved without durable dispatch | Refuse compatibility recovery; admit no operation and release nothing |
| Persisted pre-dispatch stop or rejection | Refuse recovery mutation; retain the original recorded error and bytes |
| Changed prompt or incomplete runtime/client/dispatch identity | Refuse before provider-history lookup or writer mutation |
| Exact authenticated history at the applicable current recovery port | Settle through the existing inference.control owner; never start another turn |
| Missing or ambiguous history | Keep indeterminate execution and its reservation; infer no zero usage |
| Exact signed recovery retry | Observe only the original committed state, full execution/receipt/key binding and permitted revision |
| Changed evidence, stale/future receipt or mismatched revision | Refuse; do not append, overwrite the archive or release twice |
| Exact signed retirement | Apply current two-person, freshness and original-revision-plus-one checks; usage remains unknown |
| AbortPendingOwner | Hold capacity until the exact durable negative owner acknowledgement is committed |

An immutable terminal observation preserves optional usage: unknown remains
unknown. The signed actor's current digest-only output marker is preserved; it
does not recover provider plaintext. Normal duplicate-run/reopen paths retain
their existing durable-control contract and cannot obtain another physical send
permit.

## Durable Enter and definitely-pre-effect abort

The intelligence run's compiled Codex digest and current lifecycle generation
come from its authenticated handoff. The initial admission payload digest can
differ from that compiled digest. Early abort records exact negative admission
evidence; it is not a compiled Enter, provider terminal observation or permission
to retry with another digest.

The Agentd effect owner appends and synchronizes Enter before a fresh
acknowledgement permits physical send. Cold replay of the same frame returns an
idempotent observation, not another permit. The worker consumes its pre-effect
proof before awaiting Enter. Lost/duplicate Enter acknowledgement and later
final-use failure keep the unknown execution owned and do not resend it.

Definitely-pre-effect abort is persisted through the same owner. Public stop
accepts Reserved only; Dispatching requires the original pre-effect token. The
single writer records AbortPendingOwner before requesting the exact negative
acknowledgement. Until binding, reason and checked next revision are committed,
the reservation remains held. Changed evidence cannot acknowledge another
request.

Thread unsubscribe follows a definitely Prepared cancellation or durable
terminal settlement. An EffectPossible thread is retained across bounded worker
transport shutdown. This ordering does not itself prove that an ephemeral
provider thread retains history after disconnect or restart.

## Unresolved operation procedure

Keep the original journal and archive. Diagnostics should include safe operation
identifiers, generation, state and whether usage is unknown. Do not delete,
truncate, replace or clone a journal to free capacity. Do not automatically
switch request IDs, replay a turn, reset an owner or treat operator
acknowledgement as physical terminal evidence.

If exact authenticated history or current independently signed recovery evidence
becomes available, use the corresponding current owner port. Otherwise quarantine
the operation and escalate to the inference.control and provider owners. Process
death, lease expiry, timeout, absent history or an unbound support statement
cannot establish non-execution. This runbook supplies no force-resolution or
refund protocol.

## Retention, monitoring and evidence limits

Deployment qualification must establish history retention across disconnect,
worker restart and App Server restart. Retention is a separate lifecycle/privacy
contract; a fixed TTL is not negative execution evidence.

Monitor indeterminate count/age, held capacity, journal capacity, recovery
outcomes, missing usage, authority denials and cancellation-to-interrupt latency
at the applicable current owner. Current metrics and signed recovery source
interfaces do not establish complete deployed monitoring or late-usage
qualification. Existing turn-start acknowledgement grace is unchanged.

The reference local worker's counters remain process-local. Its expired-policy
cleanup is restricted to the unsigned qualification reference and cannot clean up
signed local-model resources or an unknown hosted run.

## Regression identities

Existing `native_run_control_tests.rs`, `native_recovery_tests.rs` and signed
archive/recovery cases retain their current oracles. Historical missing,
Reserved and pre-stopped cases are adapted to the current compatibility API;
legacy missing bindings remain an error without journal mutation.
`codex_effect_owner_tests.rs` retains original owner identity, cold replay and
actual subprocess crash-cut tests. `native_control_tests.rs` and
`control_actor_owner_tests.rs` cover durable negative acknowledgement/capacity.
`native_run_monitor_tests.rs`, `native_pre_effect_tests.rs` and
`native_thread_lifecycle_tests.rs` cover compiled binding, pre-effect proof and
cleanup-state ordering.

These are source test identities. Cleanup fixtures do not inject a real network
lost acknowledgement. No Rust/native, hardware, history-retention or independent
acceptance pass is claimed by this document.
