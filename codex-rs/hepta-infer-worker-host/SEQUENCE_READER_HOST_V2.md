# Sequence Reader async host V2

This opt-in host composes the existing D Unix acquisition client with the C
provider and B authorized worker. It consumes an already assigned ordinary
inference.control record. It does not activate Agentd, issue an authority grant,
select a source or release, reserve/assign capacity, settle tokens, or implement
the synchronous CellPopulation control port.

## Construction and explicit dependencies

`UnixFinalUseAuthorizer::into_sequence_reader_host` consumes the configured
authorizer and calls D's existing worker factory with an existing metrics owner.
The opaque host retains both objects, so issuer revocation updates and the
worker's sole claim use the same verifier/nonce store. It has no verifier getter,
replacement worker, signer, default scope or new authority store.

The embedding host must already own:

- independently admitted artifact and original immutable sequence;
- current principal/purpose, Cell/Circuit lease, scope and NDU selection;
- real ordinary reservation and assignment, and eventual budget settlement;
- the selected worker, original control/metrics journals and protected issuer;
- a stable, durable request-to-acquisition-file mapping.

The C plan binds supplied data; its digest is not proof that these admission
facts are true. The D protocol is not evidence that an independent issuer is
actually deployed or supports the requested operation.

## State machine

`run_existing(provider, context, control, attempt_file, resources).await`
first freezes the complete V2 plan, locks/checks the attempt file and uses B's
original readback to validate the full ordinary owner and worker binding.

| Existing facts | Behavior |
|---|---|
| Both execution WALs contain the exact matching numerical result and execution digest | Return `Recovered`; no issuer request, claim, model call or journal append |
| Any host acquisition attempt, control result/intent without matching terminal worker fact, or worker intent/attempt | `ReconcileOnly`; never acquire or execute again |
| Poisoned/corrupt/mismatched owner or fence | Return the explicit error; no acquisition; original reconciliation remains required |
| Bound ordinary owner is not Assigned | No acquisition; preserve existing lifecycle state |
| All fresh, Assigned and original worker preflight succeeds | Fsync host acquisition fence, acquire once, rebuild identical plan, enter original C/B/worker |

Before the first issuer future is polled, a 40-byte record containing a versioned
domain and full plan digest is written and `sync_all` completes. An exclusive
file lock is held across the await and dispatch. This record means acquisition
may have been attempted; it is not a worker dispatch intent or numerical fact.

Denied, Unsupported, invalid response, connection loss, cancellation, late grant,
revocation, numerical failure and uncertain persistence never clear this fence.
A later call can recover an exact committed result or remain unresolved; it
cannot fetch another grant. The original worker retains the sole signed claim,
current revocation effect fence, dispatch-intent ordering and result validation.

## File owner and recovery limits

The host must durably establish and protect the file's directory entry before
passing the open regular file. It must reopen the original file for the same
request and retain it with that request's other facts. It must not substitute,
truncate, unlink, reset or re-create a missing file to retry unresolved work.
The API does not choose paths, create files, repair partial records or authorize
a new request ID. Only the existing request owner may explicitly retire work
and admit a different request through its ordinary policy.

Every competing owner must independently open that original file. A cloned,
duplicated or inherited alias must not concurrently lock/unlock, seek or write
it: Rust documents alias locking behavior as platform-dependent/unspecified,
and cloned files share a seek position. The mutual-exclusion test covers
independent opens only. See the standard-library [try_lock](https://doc.rust-lang.org/std/fs/struct.File.html#method.try_lock)
and [try_clone](https://doc.rust-lang.org/std/fs/struct.File.html#method.try_clone)
contracts; the API does not turn an arbitrary shared descriptor into a new owner.

A partial, oversized or mismatched record fails closed. File locks fence
cooperating owners; this is not an external anti-rollback oracle. The new fence
and B's two WALs are not an atomic three-store transaction. A durable acquisition
fence without a complete result intentionally remains reconcile-only, including
when no computation actually happened.

## Measurements and verification scope

The returned receipt is the original model receipt. It does not include issuer
latency, whole host wall time, full allocator memory, energy, or Cell host queue
time. Supplied resource samples keep their existing measurement semantics.
No token quota is settled by this helper.
The by-value resource sample is supplied before the async wait; it does not
establish whole-invocation CPU or peak memory for the subsequent host call.

Tests exercise the real Unix transport and existing CPU Q24 Reader using local
issuer/admission fixtures. They cover cancellation after the server receives the
request but before either execution WAL changes, followed by drop/open recovery
of the host and original file with no further socket contact. Such reopening is
within the same test process, not an independent OS process or a deployment test.
Recovery across different program images is outside this batch's qualification;
the reopening test retains the original provider/runtime identity.
Existing C/D source and executable identities must remain separately preserved;
only the final combined source tip is eligible for a full-crate test claim.
